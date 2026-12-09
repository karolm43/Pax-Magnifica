/**
 * Real-time GPU recording of the live game window (T-0264, `docs/trailer/RULES.md` section 1).
 *
 * Chromium runs headed and fullscreen on the 2560x1440 display. ffmpeg's `gfxcapture`
 * (Windows.Graphics.Capture) grabs that one window, so the desktop, the cursor and other
 * windows never reach the clip, and AMD's AMF encoder writes H.264 at 60 fps while the scene plays.
 * One second of footage costs one second of recording.
 *
 * Measured on this machine (RX 6750 XT, ffmpeg 9.0.2), 2026-12-09:
 * - `gfxcapture -> hwdownload,format=bgra -> h264_amf`: 59-60 fps at 0.97x real time; a
 *   canvas animating every frame kept 296 of 300 frames unique.
 * - Converting to yuv420p on the CPU first (`-pix_fmt`) drops to ~10 fps, and keeping the
 *   frames on the GPU (`scale_d3d11`, `vpp_amf`, `vsrc_amf`) fails with this AMF build, so AMF
 *   takes the BGRA frames and converts them itself.
 * - AMF writes BT.709 limited-range samples (white = 235, green = 173) but flags the stream as
 *   full range; `setparams` on the frames and `h264_metadata` on the stream rewrite the flags
 *   (container and SPS) so Resolve does not lift the blacks.
 * - Timestamps are real time: a page clock drawn into every frame advanced 8003 ms over 8 s of
 *   clip while the page itself rendered at ~30 fps.
 *
 * The page is laid out at 1920x1080 CSS pixels and drawn at 4/3 density, so every fixture and
 * zoom value tuned for 1080p frames the same way, only sharper.
 */
import { chromium, type Browser, type Page } from "playwright";
import { execFileSync, spawn, type ChildProcessWithoutNullStreams } from "node:child_process";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import { FRONTEND_URL } from "./ports";

export const CAPTURE_WIDTH = 2560;
export const CAPTURE_HEIGHT = 1440;
export const CAPTURE_FPS = 60;
/** CSS layout size of the page: the 1080p layout drawn at {@link DEVICE_SCALE}. */
export const CSS_WIDTH = 1920;
export const CSS_HEIGHT = 1080;
const DEVICE_SCALE = CAPTURE_WIDTH / CSS_WIDTH;

/** Keep rendering at full rate whatever covers the window. */
const NO_THROTTLE = [
  "--disable-backgrounding-occluded-windows",
  "--disable-renderer-backgrounding",
  "--disable-background-timer-throttling",
  "--disable-features=CalculateNativeWinOcclusion",
];

export type LivePage = { browser: Browser; page: Page };

/** Opens the game fullscreen at 2560x1440 device pixels (1920x1080 CSS). */
export async function openLivePage(
  path = "/game",
  ready = "[data-table-scroller]",
): Promise<LivePage> {
  const browser = await chromium.launch({
    headless: false,
    args: [
      `--force-device-scale-factor=${DEVICE_SCALE}`,
      "--window-position=0,0",
      `--window-size=${CAPTURE_WIDTH},${CAPTURE_HEIGHT}`,
      "--hide-scrollbars",
      ...NO_THROTTLE,
    ],
  });
  // `viewport: null`: the page takes the real window size, so the capture is never resampled.
  const context = await browser.newContext({ viewport: null });
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  const { windowId } = await cdp.send("Browser.getWindowForTarget");
  await cdp.send("Browser.setWindowBounds", { windowId, bounds: { windowState: "fullscreen" } });
  await cdp.detach().catch(() => undefined);
  await page.goto(`${FRONTEND_URL}${path}`, { waitUntil: "load" });
  await page.waitForSelector(ready, { timeout: 60_000 });
  await assertLayout(page);
  return { browser, page };
}

async function assertLayout(page: Page): Promise<void> {
  const raw = await page.evaluate("JSON.stringify([innerWidth, innerHeight, devicePixelRatio])");
  const [width, height, ratio] = JSON.parse(String(raw)) as [number, number, number];
  const device = [Math.round(width * ratio), Math.round(height * ratio)];
  if (Math.abs(device[0] - CAPTURE_WIDTH) > 1 || Math.abs(device[1] - CAPTURE_HEIGHT) > 1) {
    throw new Error(
      `the page is ${width}x${height} CSS at ${ratio} (${device.join("x")} device), ` +
        `expected ${CAPTURE_WIDTH}x${CAPTURE_HEIGHT}: is the display 2560x1440 at 100 % scaling?`,
    );
  }
}

export type Mark = { label: string; atMs: number };

export type RecordingReport = {
  output: string;
  /** Wall-clock ms between the first captured frame and the stop request. */
  durationMs: number;
  /** Largest gap seen between real time and the encoded time (the pipeline's backlog). */
  maxLagMs: number;
  /** ffmpeg stopped making progress and was killed; the clip ends where the encoder was. */
  killed: boolean;
  marks: Mark[];
  /**
   * The page's long tasks (main thread blocked > 50 ms), in clip time: where the picture can
   * freeze. Compositor animations keep moving through them, everything else stops.
   */
  stalls: { atMs: number; ms: number }[];
};

/**
 * Records the page's window from {@link start} to {@link stop}. `now` and every mark are ms
 * since the first captured frame, so a mark is the clip's own timecode (give or take one
 * progress tick, 50 ms); the sidecar JSON carries them to the edit.
 */
export class LiveRecorder {
  readonly page: Page;
  readonly output: string;
  private ffmpeg: ChildProcessWithoutNullStreams | null = null;
  private done: Promise<void> = Promise.resolve();
  private startedAt = 0;
  /** Output time ffmpeg has encoded so far, from its `-progress` stream. */
  private encodedMs = 0;
  private maxLagMs = 0;
  /** When the encoded time last moved (the stop's watchdog). */
  private lastProgressAt = 0;
  private pageZero = 0;
  private stderr = "";
  private readonly marks: Mark[] = [];

  constructor(page: Page, output: string) {
    this.page = page;
    this.output = output;
  }

  get now(): number {
    return Date.now() - this.startedAt;
  }

  /** The file ffmpeg writes during the take. */
  private get recording(): string {
    return this.output.replace(/\.mp4$/, ".rec.mkv");
  }

  async start(): Promise<void> {
    mkdirSync(dirname(this.output), { recursive: true });
    const token = `CUSTODIAN-TRAILER-${process.pid}-${Date.now()}`;
    await lockTitle(this.page, token);
    await startHeartbeat(this.page);
    await this.page.evaluate(
      `(() => {
        window.__trailerStalls = [];
        // One observer per page; later takes on the same page only reset the list.
        if (window.__trailerStallObserver) return;
        window.__trailerStallObserver = true;
        new PerformanceObserver((list) => {
          for (const e of list.getEntries()) {
            window.__trailerStalls.push({ start: e.startTime, ms: e.duration });
          }
        }).observe({ type: "longtask" });
      })()`,
    );
    // Chromium needs a moment to push the new title to the OS window.
    await this.page.waitForTimeout(400);
    const ffmpeg = spawn(
      "ffmpeg",
      [
        "-hide_banner", "-loglevel", "error", "-y",
        "-progress", "pipe:1", "-stats_period", "0.05",
        "-filter_complex",
        `gfxcapture=window_title=${token}:capture_cursor=0:max_framerate=${CAPTURE_FPS},` +
          // The frames themselves carry the range and matrix, or the muxer tags BGRA's full range.
          "hwdownload,format=bgra,setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709",
        "-c:v", "h264_amf", "-rc", "cqp", "-qp_i", "16", "-qp_p", "16", "-quality", "quality",
        "-bsf:v",
        "h264_metadata=video_full_range_flag=0:colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
        "-fps_mode", "cfr", "-r", String(CAPTURE_FPS),
        // Matroska while recording: a killed ffmpeg still leaves a playable file (an MP4
        // without its index is lost). `stop` remuxes it to the MP4 the edit uses.
        this.recording,
      ],
      { stdio: ["pipe", "pipe", "pipe"] },
    );
    this.ffmpeg = ffmpeg;
    ffmpeg.stdin.on("error", () => undefined);
    ffmpeg.stderr.on("data", (chunk: Buffer) => {
      this.stderr += chunk.toString();
    });
    this.done = new Promise((resolve, reject) => {
      ffmpeg.on("error", reject);
      ffmpeg.on("close", (code) =>
        code === 0 ? resolve() : reject(new Error(`ffmpeg exited ${code}: ${this.stderr}`)),
      );
    });
    const first = new Promise<number>((resolve, reject) => {
      const timer = setTimeout(
        () => reject(new Error("gfxcapture produced no frame in 15 s")),
        15_000,
      );
      this.done.catch((error: unknown) => {
        clearTimeout(timer);
        reject(error instanceof Error ? error : new Error(String(error)));
      });
      readProgress(ffmpeg, (frame, outMs) => {
        if (frame <= 0 || outMs < 0) return;
        if (outMs > this.encodedMs) this.lastProgressAt = Date.now();
        this.encodedMs = outMs;
        if (this.startedAt === 0) {
          clearTimeout(timer);
          this.startedAt = Date.now() - outMs;
          resolve(this.startedAt);
        } else {
          this.maxLagMs = Math.max(this.maxLagMs, this.now - outMs);
        }
      });
    });
    await first;
    // Page clock at clip zero, to turn the long tasks' `startTime` into clip time.
    const pageNow = Number(await this.page.evaluate("performance.now()"));
    this.pageZero = pageNow - this.now;
  }

  /** Lets the scene play for `ms` of real time. */
  async hold(ms: number): Promise<void> {
    if (ms > 0) await new Promise((resolve) => setTimeout(resolve, ms));
  }

  /**
   * Waits until `predicate` holds in the page; returns the clip time it did. Polls every 50 ms:
   * each poll is a task on the page's main thread, and the take is what that thread is drawing.
   */
  async until(predicate: string, maxMs: number): Promise<number> {
    const limit = Date.now() + maxMs;
    for (;;) {
      if (await this.page.evaluate(predicate)) return this.now;
      if (Date.now() > limit) throw new Error(`live recorder: "${predicate}" never held`);
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
  }

  /** Notes a moment of the clip for the edit (the sidecar's `marks`). */
  mark(label: string): number {
    const atMs = this.now;
    this.marks.push({ label, atMs });
    return atMs;
  }

  /**
   * Ends the take at this instant. Under load (a bot table eats the CPU) the encoder runs behind
   * real time, and `q` drops whatever is still queued, so the stop first waits for the encoded
   * time to reach the stop instant, for as long as the encoder keeps moving; the window must keep
   * its last picture meanwhile, so close it only after. Only an encoder with no progress for
   * {@link STALL_MS} is killed, and even then the Matroska recording survives and is remuxed.
   */
  async stop(): Promise<RecordingReport> {
    const durationMs = this.now;
    const rawStalls = JSON.parse(
      String(await this.page.evaluate("JSON.stringify(window.__trailerStalls ?? [])")),
    ) as { start: number; ms: number }[];
    const stalls = rawStalls
      .map((s) => ({ atMs: Math.round(s.start - this.pageZero), ms: Math.round(s.ms) }))
      .filter((s) => s.atMs >= 0);
    const stalled = () => Date.now() - this.lastProgressAt > STALL_MS;
    while (this.encodedMs < durationMs && !stalled()) {
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
    let killed = false;
    const ffmpeg = this.ffmpeg;
    if (ffmpeg) {
      ffmpeg.stdin.write("q");
      ffmpeg.stdin.end();
      // ffmpeg reads `q` between frames and flushes its queue; kill it only if it stops moving.
      const watchdog = setInterval(() => {
        if (stalled()) {
          killed = true;
          ffmpeg.kill();
        }
      }, 500);
      await this.done
        .catch((error: unknown) => {
          if (!killed) throw error;
        })
        .finally(() => clearInterval(watchdog));
    }
    remux(this.recording, this.output);
    const report: RecordingReport = {
      output: this.output,
      durationMs,
      maxLagMs: Math.round(this.maxLagMs),
      killed,
      marks: this.marks,
      stalls,
    };
    writeFileSync(this.output.replace(/\.mp4$/, ".json"), `${JSON.stringify(report, null, 2)}\n`);
    return report;
  }
}

/** No encoder progress for this long = ffmpeg is stuck. */
const STALL_MS = 15_000;

/** Matroska recording → MP4 for the edit (stream copy, index up front), then the MKV goes. */
function remux(recording: string, output: string): void {
  execFileSync("ffmpeg", [
    "-hide_banner", "-loglevel", "error", "-y",
    "-i", recording, "-c", "copy", "-movflags", "+faststart", output,
  ]);
  rmSync(recording, { force: true });
}

/**
 * Gives the window a unique title and keeps it: `gfxcapture` finds the window by title, and the
 * app would otherwise rename it (`useDocumentTitle`) between the lock and the capture start.
 */
async function lockTitle(page: Page, token: string): Promise<void> {
  if (!/^[A-Z0-9-]+$/.test(token)) throw new Error(`bad window token ${token}`);
  await page.evaluate(
    `(() => {
      // A second take on the same page: drop the previous lock, or the new title is swallowed.
      delete document.title;
      document.title = "${token}";
      Object.defineProperty(document, "title", {
        configurable: true,
        get: () => "${token}",
        set: () => undefined,
      });
    })()`,
  );
}

/**
 * Windows.Graphics.Capture hands over a frame only when the window presents a new one, so a still
 * board delivers nothing: the constant-rate output cannot fill the gap up to the stop, and ffmpeg
 * waits on the source instead of reading `q`. One CSS pixel in the black top-left corner flips
 * between #000 and #010101 every animation frame, so the window presents at the display rate;
 * the change is invisible and vanishes in limited-range encoding.
 */
async function startHeartbeat(page: Page): Promise<void> {
  await page.evaluate(
    `(() => {
      if (window.__trailerHeartbeat) return;
      const dot = document.createElement("div");
      dot.setAttribute("aria-hidden", "true");
      dot.style.cssText =
        "position:fixed;left:0;top:0;width:1px;height:1px;z-index:2147483647;pointer-events:none;background:#000";
      document.documentElement.appendChild(dot);
      let on = false;
      const beat = () => {
        on = !on;
        dot.style.background = on ? "#010101" : "#000";
        requestAnimationFrame(beat);
      };
      window.__trailerHeartbeat = true;
      requestAnimationFrame(beat);
    })()`,
  );
}

/**
 * Feeds every `-progress` report to `onReport` (`frame=` and `out_time_us=` of the latest block)
 * for the life of the process; reading it also keeps ffmpeg from blocking on a full pipe.
 */
function readProgress(
  ffmpeg: ChildProcessWithoutNullStreams,
  onReport: (frame: number, outMs: number) => void,
): void {
  let buffer = "";
  let frame = 0;
  ffmpeg.stdout.on("data", (chunk: Buffer) => {
    buffer += chunk.toString();
    let newline = buffer.indexOf("\n");
    while (newline >= 0) {
      const line = buffer.slice(0, newline).trim();
      buffer = buffer.slice(newline + 1);
      newline = buffer.indexOf("\n");
      const [key, value] = line.split("=");
      if (key === "frame") frame = Number(value);
      if (key === "out_time_us") onReport(frame, Number(value) / 1000);
    }
  });
}