/**
 * Trailer capture (T-0247): renders every row of `trailer/shots.ts` as a 1920x1080 30 fps mp4 in
 * `trailer-out/` at the repo root, ready for the DaVinci Resolve timeline.
 *
 *   cd frontend
 *   npm run trailer:capture               # every shot
 *   $env:SHOT="20"; npm run trailer:capture   # only Nova Seed
 *
 * How it works: the dev pages can freeze an animation at `?at=<ms>` (see `DevFxPage.tsx`), and
 * `&clean=1` hides their dev chrome and gives the stage the whole 1920x1080 window. The harness
 * navigates once per frame at `at = round(i * 1000/30)`, waits for the page's `data-frozen` ready
 * signal, screenshots the window as PNG, then encodes the frames with ffmpeg
 * (`-framerate 30 -c:v libx264 -crf 12 -preset slow -pix_fmt yuv420p`).
 *
 * Playwright's own `recordVideo` is not used: it compresses dark space gradients badly. A reload
 * per frame is slow but deterministic - the same tree gives the same frames.
 *
 * The servers (:8100 backend, :5273 dev server) come from `playwright.trailer.config.ts`; nothing
 * in `saves/` or on :8000/:5173 is touched. `trailer-out/` is git-ignored.
 */
import { test, expect, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, rmSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { FPS, TRAILER_SHOTS, frameCount, frameMs, shotFileName, shotUrl, type TrailerShot } from "./shots";

/** `trailer-out/` at the repo root: `frontend/trailer/` + two levels up. */
const OUT_DIR = fileURLToPath(new URL("../../trailer-out/", import.meta.url));

/** Where the PNG frames of one shot wait for ffmpeg (deleted after encoding). */
function frameDir(shot: TrailerShot): string {
  return join(OUT_DIR, ".frames", shotFileName(shot).replace(/\.mp4$/, ""));
}

/** The ready signal of the page: `/dev/fx` puts the frozen time in `data-frozen`, `/dev/units` a flag. */
function readySelector(shot: TrailerShot, at: number): string {
  return shot.stage === "fx" ? `[data-frozen="${at}"]` : "[data-frozen]";
}

/**
 * Makes every reload of this browser context replay the same random run.
 *
 * The pages randomise parts of an effect on mount: the battle volley picks which ship each
 * projectile aims at (`BattleVolley.tsx`), and its bow/jitter offsets; a reload per frame would
 * otherwise take a different random target for every frame and the impact would jump around the
 * field (the flicker the orchestrator saw on shot 16, frames 30-53). A seeded PRNG (mulberry32)
 * installed as `Math.random` before the first navigation runs in every new document with the same
 * seed, so frame `at=500` is the same in every render of the shot.
 *
 * Only randomness is pinned - not `performance.now()`/`Date.now()`: the animations and React
 * schedule on real time, and the freeze (`?at=`) already moves every WAAPI/CSS animation to the
 * requested instant.
 */
async function seedRandom(page: Page, seed: number): Promise<void> {
  await page.addInitScript((value: number) => {
    let state = value >>> 0;
    Math.random = () => {
      state = (state + 0x6d2b79f5) >>> 0;
      let t = state;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }, seed);
}

/** The seed of a shot: the number and slug, so two shots never share a random run by accident. */
function shotSeed(shot: TrailerShot): number {
  let hash = 2166136261 ^ shot.number;
  for (const char of shot.slug) hash = Math.imul(hash ^ char.charCodeAt(0), 16777619);
  return hash >>> 0;
}

function ffmpeg(args: string[]): void {
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...args], { stdio: "inherit" });
}

/** Screenshot every frame of one shot and encode it; returns the written mp4 path. */
async function renderShot(page: Page, shot: TrailerShot): Promise<string> {
  const dir = frameDir(shot);
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  const count = frameCount(shot);
  // Every reload must replay the same random run, or the effect jumps between frames.
  await seedRandom(page, shotSeed(shot));

  for (let index = 0; index < count; index += 1) {
    const at = frameMs(index);
    // A page load can occasionally miss the ready signal under memory pressure (the 181st reload
    // of the portrait scene did once); one clean reload is enough, and every frame is a fresh
    // deterministic run anyway.
    for (let attempt = 1; ; attempt += 1) {
      await page.goto(shotUrl(shot, at), { waitUntil: "load", timeout: 60_000 });
      // The page documents `data-frozen` as "the frame is ready": the animation is paused at `at`.
      try {
        await page.waitForSelector(readySelector(shot, at), { state: "attached", timeout: 60_000 });
        break;
      } catch (error) {
        if (attempt >= 2) throw error;
        console.log(`[trailer] ${shotFileName(shot)}: ${at} ms missed data-frozen, reloading once`);
      }
    }
    // The recipe's own length, so a change in the tables cannot silently shorten a clip.
    if (shot.stage === "fx") {
      const duration = await page.getByRole("region", { name: "Stage" }).getAttribute("data-duration");
      expect(
        Number(duration),
        `${shotFileName(shot)}: the recipe is ${duration} ms, trailer/shots.ts says ${shot.durationMs} ms`,
      ).toBe(shot.durationMs);
    }
    // Web fonts settle after `load`; the frozen CSS state must not be painted with a fallback face.
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({
      path: join(dir, `${String(index).padStart(4, "0")}.png`),
      // Never "disabled": finishing the CSS animations would unfreeze the effect.
      animations: "allow",
      caret: "hide",
    });
  }

  mkdirSync(OUT_DIR, { recursive: true });
  const output = join(OUT_DIR, shotFileName(shot));
  ffmpeg([
    "-framerate", String(FPS),
    "-i", join(dir, "%04d.png"),
    "-c:v", "libx264",
    "-crf", "12",
    "-preset", "slow",
    "-pix_fmt", "yuv420p",
    "-movflags", "+faststart",
    output,
  ]);
  rmSync(dir, { recursive: true, force: true });
  return output;
}

// `SHOT=20` renders one shot only; without it every shot of the trailer except the flagged ones.
const only = process.env.SHOT?.trim();
const shots = TRAILER_SHOTS.filter(
  (shot) => (!shot.skip || only === String(shot.number)) && (!only || String(shot.number) === only),
);

if (!only) {
  for (const shot of TRAILER_SHOTS.filter((row) => row.skip)) {
    console.log(`[trailer] skipped ${shotFileName(shot)}: ${shot.skip}`);
  }
}

if (shots.length === 0) {
  throw new Error(
    `trailer: SHOT="${only}" matches no shot (have ${TRAILER_SHOTS.map((shot) => shot.number).join(", ")})`,
  );
}

test.describe.configure({ mode: "serial" });

for (const shot of shots) {
  test(`shot ${shot.number} ${shot.slug}`, async ({ page }) => {
    const started = Date.now();
    const output = await renderShot(page, shot);
    const seconds = ((Date.now() - started) / 1000).toFixed(1);
    expect(existsSync(output), `${output} was written`).toBe(true);
    console.log(`[trailer] ${shotFileName(shot)} (${frameCount(shot)} frames, ${seconds} s) -> ${output}`);
  });
}
