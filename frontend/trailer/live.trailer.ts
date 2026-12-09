/**
 * Live game shots of the trailer (T-0250) - the real game, recorded in real time.
 *
 *   cd frontend
 *   npm run trailer:capture                    # every dev-page shot of `shots.ts`
 *   $env:KIND="live"; npm run trailer:capture  # every live shot
 *   $env:KIND="live"; $env:SHOT="20"; npm run trailer:capture   # only Nova Seed
 *
 * A shot: build the fixture (`trailer/fixtures/`, real routes + a God-Mode presentation patch),
 * open the game at exactly 1920x1080, switch the game's clean view on (H), start the CDP
 * screencast, play the action through the normal routes, stop, re-sample to 30 fps and encode.
 *
 * The clip's timeline is trimmed to the measured instants: it opens one second before the hero is
 * used, on the settled full map, and keeps the portrait scene and the whole board effect. During
 * the board effect the map's own camera pushes in (eased, 1.3x) onto the target system.
 *
 * `trailer/live/capture.ts` explains the screencast, the exact frame size and what `duplicates`
 * in the report means. The servers (:8100 backend, :5273 dev server) come from
 * `playwright.trailer.config.ts`; nothing in `saves/` or on :8000/:5173 is touched.
 */
import { test, expect } from "@playwright/test";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import {
  dismissTutorial,
  encodeFrames,
  ensureCleanView,
  ffprobe,
  installCaptureCss,
  openGamePage,
  pressCleanView,
  pushIn,
  retime,
  saveStills,
  setCameraOnBoard,
  startScreencast,
  waitUntil,
} from "./live/capture";
import { Api } from "./live/api";
import { BACKEND_URL } from "./live/ports";
import {
  activateTarget,
  endTacticalAction,
  moveWarSun,
  prepareNovaSeedGame,
  waitForNovaSeed,
} from "./fixtures/muaat-nova";
import { frameDir, OUT_DIR, stillsDir } from "./paths";
import { isLiveShot, shotFileName, TRAILER_SHOTS, type LiveShot } from "./shots";

/** Board lead before the hero is used (`SCENARIUSZ`: the map settles, then the hero). */
const LEAD_MS = 1000;
/** The portrait scene at full length: 5600 ms + the 450 ms fade (`KeyMomentStage`). */
const SCENE_MS = 6050;
/** The board effect's own length (`HERO_BOARD_FX.muaathero.ms`). */
const BOARD_MS = 9000;
/** Tail after the board effect, so the clip ends on the settled supernova. */
const TAIL_MS = 400;
/** The opening camera: the whole hex board fits and is centred. */
const OPENING_ZOOM = 0.4;
/** The push-in factor; at 0.52 the target system sits in the middle of the frame. */
const PUSH_IN_FACTOR = 1.3;
const PUSH_IN_MS = 3000;

const only = process.env.SHOT?.trim();
const shots = TRAILER_SHOTS.filter(isLiveShot).filter(
  (shot) => !only || String(shot.number) === only,
);

if (shots.length === 0) {
  throw new Error(
    `trailer: SHOT="${only ?? ""}" matches no live shot (live: ${TRAILER_SHOTS.filter(isLiveShot)
      .map((shot) => shot.number)
      .join(", ")})`,
  );
}

test.describe.configure({ mode: "serial" });

for (const shot of shots) {
  test(`shot ${shot.number} ${shot.slug} (live)`, async () => {
    const started = Date.now();
    const report = await recordLiveShot(shot);
    const seconds = ((Date.now() - started) / 1000).toFixed(1);
    console.log(
      `[trailer] ${shotFileName(shot)}: ${report.probe.width}x${report.probe.height} ` +
        `${report.probe.fps} fps, ${report.probe.frames} frames (${report.probe.durationSec.toFixed(2)} s), ` +
        `source ${report.sourceFps.toFixed(1)} fps, ${report.duplicates} duplicated frames ` +
        `(${seconds} s) -> ${report.output}`,
    );
  });
}

type LiveReport = {
  output: string;
  probe: ReturnType<typeof ffprobe>;
  sourceFps: number;
  duplicates: number;
  stills: string[];
};

async function recordLiveShot(shot: LiveShot): Promise<LiveReport> {
  const scene: string = shot.scene;
  if (scene !== "nova-seed") throw new Error(`no live scene builder for ${scene}`);
  mkdirSync(OUT_DIR, { recursive: true });
  const name = shotFileName(shot).replace(/\.mp4$/, "");
  const api = new Api(BACKEND_URL);

  const game = await prepareNovaSeedGame(api);
  const { browser, page } = await openGamePage();
  let frames = "";
  let retimed = "";
  try {
    await dismissTutorial(page);
    await installCaptureCss(page, true);
    await pressCleanView(page);
    await page.mouse.move(1, 1);

    // The tactical action that arms Nova Seed happens before the camera rolls; the decision it
    // raises waits for the recording to start.
    await activateTarget(api, game);
    await moveWarSun(api, game);
    const nova = await waitForNovaSeed(api, game);
    await ensureCleanView(page);

    // Opening frame: the whole hex board, centred, settled before recording starts.
    await setCameraOnBoard(page, OPENING_ZOOM);
    await page.waitForTimeout(1500);

    frames = frameDir(name);
    const screencast = await startScreencast(page, frames);

    // One second of the settled full map, then the hero is used.
    await page.waitForTimeout(LEAD_MS);
    await api.post("/offers/accept", {
      actor_id: game.muaat,
      offer_id: nova.id,
      params: {},
    });
    const acceptedAt = Date.now() - screencast.startedAt;

    await page.waitForSelector('[data-kind="hero"]', { timeout: 15_000 });
    const sceneAt = Date.now() - screencast.startedAt;

    // The decision window took the clean view away; the portrait scene covers the switch back.
    await page.waitForTimeout(900);
    await ensureCleanView(page);
    await endTacticalAction(api, game).catch((error: unknown) => {
      console.log(`[trailer] shot ${shot.number}: ending the action failed: ${String(error)}`);
    });

    // The board effect begins when the portrait ends: push in onto the target while it plays.
    await waitUntil(screencast.startedAt + sceneAt + SCENE_MS);
    const pushMs = await pushIn(
      page,
      OPENING_ZOOM,
      OPENING_ZOOM * PUSH_IN_FACTOR,
      game.target,
      PUSH_IN_MS,
    );
    console.log(`[trailer] shot ${shot.number}: camera push-in ${pushMs.toFixed(0)} ms`);

    // Hold the framing to the end of the effect, then stop.
    const trimFrom = acceptedAt - LEAD_MS;
    const trimTo = sceneAt + SCENE_MS + BOARD_MS + TAIL_MS;
    await waitUntil(screencast.startedAt + trimTo + 300);
    const recording = await screencast.stop();

    const durationMs = trimTo - trimFrom;
    retimed = `${frames}-out`;
    const timing = retime(recording, trimFrom, durationMs, retimed);
    const output = join(OUT_DIR, shotFileName(shot));
    encodeFrames(timing.dir, output);
    const probe = ffprobe(output);
    const stills = saveStills(output, stillsDir(name));

    expect(probe.width, "clip width").toBe(1920);
    expect(probe.height, "clip height").toBe(1080);
    expect(probe.fps, "clip frame rate").toBe("30/1");
    expect(probe.frames, "clip frames").toBe(Math.round((durationMs * 30) / 1000));
    expect(timing.frames, "retimed frames").toBe(probe.frames);
    expect(timing.duplicates / timing.frames, "duplicated frames share").toBeLessThan(0.2);
    expect(sceneAt, "the portrait scene was not found inside the recording").toBeGreaterThan(
      LEAD_MS,
    );
    expect(acceptedAt, "the hero was not used inside the recording").toBeGreaterThan(0);

    writeFileSync(
      join(OUT_DIR, `${name}.json`),
      JSON.stringify(
        {
          shot: shot.number,
          slug: shot.slug,
          scene: shot.scene,
          sourceFps: Number(timing.sourceFps.toFixed(2)),
          sourceFrames: timing.sourceFrames,
          duplicates: timing.duplicates,
          frameSize: `${recording.frameWidth}x${recording.frameHeight}`,
          leadMs: LEAD_MS,
          acceptedAtMs: Math.round(acceptedAt),
          sceneAtMs: Math.round(sceneAt),
          camera: { openingZoom: OPENING_ZOOM, pushInFactor: PUSH_IN_FACTOR, pushMs },
          trimmedFromMs: Math.round(trimFrom),
          durationMs: Math.round(durationMs),
          probe,
          stills,
        },
        null,
        2,
      ),
    );

    return {
      output,
      probe,
      sourceFps: timing.sourceFps,
      duplicates: timing.duplicates,
      stills,
    };
  } finally {
    await browser.close();
    if (frames) rmSync(frames, { recursive: true, force: true });
    if (retimed) rmSync(retimed, { recursive: true, force: true });
  }
}
