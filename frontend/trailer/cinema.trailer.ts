/**
 * Cinema shots of the trailer, recorded from the real game in real time (T-0264,
 * `docs/trailer/RULES.md`): the fullscreen headed window is captured by ffmpeg `gfxcapture` and
 * encoded by AMF at 2560x1440, 60 fps, while the scene plays. Camera moves run in the page
 * (`live/camera.ts`).
 *
 *   cd frontend
 *   $env:KIND="cinema"; npm run trailer:capture                 # every cinema shot
 *   $env:KIND="cinema"; $env:SHOT="20"; npm run trailer:capture # one shot
 *
 * The browser goes fullscreen on the 2560x1440 display for the length of the take. Every clip
 * carries {@link HANDLE_MS} of handle before and after the action for the edit, and a sidecar
 * JSON with the moments (`marks`) in clip time. Servers (:8100, :5273) come from
 * `playwright.trailer.config.ts`.
 */
import { test, expect } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import type { Page } from "playwright";
import {
  dismissTutorial,
  ensureCleanView,
  ffprobe,
  installCaptureCss,
  pressCleanView,
  saveStills,
} from "./live/capture";
import { Api } from "./live/api";
import { BACKEND_URL } from "./live/ports";
import { CAPTURE_FPS, CAPTURE_HEIGHT, CAPTURE_WIDTH, LiveRecorder, openLivePage } from "./live/gpuCapture";
import {
  armCamera,
  cameraDone,
  clearFocus,
  describeCamera,
  focusOn,
  moveCamera,
  pinOnScreen,
  unpin,
  placeCamera,
  placeGalaxy,
  playCamera,
  relaxFocus,
} from "./live/camera";
import {
  activateTarget,
  endTacticalAction,
  moveWarSun,
  prepareNovaSeedGame,
  waitForNovaSeed,
} from "./fixtures/muaat-nova";
import { HERO_SHOTS, type HeroShot } from "./fixtures/heroes";
import { declineAll, prepareTable, useHero } from "./fixtures/table";
import {
  battleStep,
  launchAttack,
  prepareBattle,
  councilVoters,
  crownWinner,
  playConverter,
  playPuppets,
  prepareConverter,
  prepareOrchestra,
  prepareCouncil,
  prepareVictory,
} from "./fixtures/scenes";
import { OUT_DIR, stillsDir } from "./paths";
import { seatName } from "./fixtures/names";

const only = process.env.SHOT?.trim();

/** Portrait scene at full length: 5600 ms + the 450 ms fade (`KeyMomentStage`). */
const SCENE_MS = 6050;
/** Room for the edit before the action starts and after it ends. */
const HANDLE_MS = 2000;
/** Whole galaxy in frame (CSS layout 1920x1080). */
const ZOOM_WIDE = 0.4;
/** Opening frame of a focused shot: the board already fills the frame. */
const ZOOM_MEDIUM = 0.85;
/** Hero effects and fleets: the focus system and its neighbours fill the frame. */
const ZOOM_CLOSE = 1.0;
/**
 * No hover during a take: the real OS cursor sits over the fullscreen window, and Chromium
 * replays a mousemove at its position whenever the board scrolls or zooms, which opens system
 * tooltips mid-shot. Scenes drive the game through the API and `dispatchEvent`, which need no hit
 * testing.
 */
const NO_POINTER_CSS = "*, *::before, *::after { pointer-events: none !important; }";
const PUSH_MS = 3200;
/** Shot 41: most of the galaxy in frame, so every bot move lands in shot. */
const ZOOM_BOTS = 0.6;
const BOTS_TAKE_MS = 90_000;
const MECATOL_POSITION = "000";
const HERO_SCENE = `!!document.querySelector('[data-kind="hero"]')`;
const SUFFIX = `${CAPTURE_HEIGHT}p${CAPTURE_FPS}`;

type CinemaShot = {
  number: number;
  slug: string;
  /** Builds the game, opens the page, records the take between `rec.start()` and the return. */
  run(open: () => Promise<Page>, record: (page: Page) => LiveRecorder): Promise<LiveRecorder>;
};

const NOVA_SEED: CinemaShot = {
  number: 20,
  slug: "nova-seed",
  async run(open, record) {
    const api = new Api(BACKEND_URL);
    const game = await prepareNovaSeedGame(api);
    const page = await open();
    await activateTarget(api, game);
    await moveWarSun(api, game);
    const nova = await waitForNovaSeed(api, game);
    await settleCamera(page, game.target);
    const rec = record(page);
    await rec.start();
    await rec.hold(HANDLE_MS);
    rec.mark("hero");
    await api.post("/offers/accept", { actor_id: game.muaat, offer_id: nova.id, params: {} });
    const sceneAt = await rec.until(HERO_SCENE, 5000);
    rec.mark("portrait");
    // Nothing touches the game while the portrait plays: a state update re-renders the whole
    // table (up to a second of main thread) and stutters the portrait's entry.
    await boardEffect(rec, page, sceneAt, 9000, game.target);
    await endTacticalAction(api, game).catch((error: unknown) => {
      console.log(`[cinema] ending the action failed: ${String(error)}`);
    });
    return rec;
  },
};

function heroShot(shot: HeroShot): CinemaShot {
  return {
    number: shot.number,
    slug: shot.slug,
    async run(open, record) {
      const api = new Api(BACKEND_URL);
      const prepared = await shot.prepare(api);
      const page = await open();
      // A hero shot is the board: the combat window a hero opens (Benediction) stays out of sight.
      // Invisible, not `display: none`: the key moment waits for the window's entry animation to
      // end, and an undisplayed element never fires `animationend`.
      await page.addStyleTag({
        content:
          '[data-tutorial-id="battle"], [data-tutorial-id="battle"] * { visibility: hidden !important; }',
      });
      await settleCamera(page, prepared.focus);
      const rec = record(page);
      await rec.start();
      await rec.hold(HANDLE_MS);
      rec.mark("hero");
      await useHero(api, prepared.seat, shot.hero, prepared.params);
      const sceneAt = await rec.until(HERO_SCENE, 5000);
      rec.mark("portrait");
      await rec.hold(900);
      // A hero that opens a window (Benediction starts a combat) blocks the H key; the capture
      // CSS pins the clean view anyway, so a refused toggle is not a failed take.
      await ensureCleanView(page).catch(() => undefined);
      await declineAll(api, prepared.table, prepared.seat).catch(() => undefined);
      await boardEffect(rec, page, sceneAt, shot.boardMs, prepared.focus);
      return rec;
    },
  };
}

/** Shot 04 - the whole galaxy at rest, then the push-in on Mecatol Rex, in the page. */
const GALAXY: CinemaShot = {
  number: 4,
  slug: "galaxy",
  async run(open, record) {
    const api = new Api(BACKEND_URL);
    await prepareTable(api, "The Embers of Muaat", () => undefined);
    const page = await open();
    await settleCamera(page);
    const rec = record(page);
    await rec.start();
    await rec.hold(HANDLE_MS);
    rec.mark("push");
    await moveCamera(page, { from: ZOOM_WIDE, to: ZOOM_CLOSE, focus: "000", ms: 9000 });
    console.log(`[cinema] ${describeCamera(await cameraDone(page))}`);
    await rec.hold(HANDLE_MS);
    return rec;
  },
};

/** Shot 26 - Stellar Converter on a Letnev world next to the Muaat fleet; no portrait scene. */
const CONVERTER: CinemaShot = {
  number: 26,
  slug: "stellar-converter",
  async run(open, record) {
    const api = new Api(BACKEND_URL);
    const scene = await prepareConverter(api);
    const page = await open();
    await settleCamera(page);
    await placeCamera(page, ZOOM_CLOSE, scene.focus);
    const rec = record(page);
    await rec.start();
    await rec.hold(HANDLE_MS);
    rec.mark("converter");
    await playConverter(api, scene);
    await rec.hold(8200 + HANDLE_MS);
    return rec;
  },
};

/** Shot 27 - the Galactic Council: the speaker reveals a law and the table votes one by one. */
const COUNCIL: CinemaShot = {
  number: 27,
  slug: "council",
  async run(open, record) {
    const api = new Api(BACKEND_URL);
    const { speaker } = await prepareCouncil(api);
    const page = await open();
    await page.addStyleTag({ content: COUNCIL_CSS });
    await page.waitForTimeout(1500);
    const rec = record(page);
    await rec.start();
    await rec.hold(HANDLE_MS);
    rec.mark("reveal");
    await api.post("/agenda/reveal", { player_id: speaker });
    await rec.hold(3000);
    for (const [i, voter] of (await councilVoters(api)).entries()) {
      // The engine names a planet that cannot vote (exhausted, 0 influence); drop it and retry.
      let planets = [...voter.planets];
      for (let attempt = 0; attempt < 12; attempt += 1) {
        try {
          await api.post("/agenda/vote", {
            player_id: voter.id,
            outcome: i % 3 === 2 ? "against" : "for",
            planets,
            trade_goods: 0,
          });
          break;
        } catch (error) {
          const bad = /Planet (\S+) cannot give votes/.exec(String(error))?.[1];
          // Every planet dropped (or none could vote): the engine wants an abstention instead.
          if (!bad || planets.length <= 1) {
            console.log(`[cinema] vote ${voter.id}: ${String(error)}`);
            await api.post("/agenda/abstain", { player_id: voter.id }).catch(() => undefined);
            break;
          }
          planets = planets.filter((planet) => planet !== bad);
        }
      }
      await rec.hold(1500);
    }
    await rec.hold(HANDLE_MS);
    return rec;
  },
};

/** Shot 29 - the Muaat seat reaches 10 points; the victory screen opens on the full table. */
const VICTORY: CinemaShot = {
  number: 29,
  slug: "victory",
  async run(open, record) {
    const api = new Api(BACKEND_URL);
    const { table, winner } = await prepareVictory(api);
    const page = await open();
    await page.addStyleTag({
      content: '[role="dialog"][aria-label="Victory"] button { visibility: hidden !important; }',
    });
    await settleCamera(page);
    const rec = record(page);
    await rec.start();
    await rec.hold(HANDLE_MS);
    rec.mark("victory");
    await crownWinner(api, table, winner);
    await rec.until(`!!document.querySelector('[role="dialog"][aria-label="Victory"]')`, 6000);
    await rec.hold(10_000);
    return rec;
  },
};

/** Shot 25 - The Blade's Orchestra: the Firmament's mask falls, the Obsidian's scene and board fx. */
const ORCHESTRA: CinemaShot = {
  number: 25,
  slug: "orchestra",
  async run(open, record) {
    const api = new Api(BACKEND_URL);
    const scene = await prepareOrchestra(api);
    const page = await open();
    await page.addStyleTag({ content: ORCHESTRA_CSS });
    await settleCamera(page);
    const rec = record(page);
    await rec.start();
    await rec.hold(HANDLE_MS);
    rec.mark("puppets");
    await playPuppets(api, scene.seat);
    const sceneAt = await rec.until(`!!document.querySelector('[data-kind="obsidian"]')`, 5000);
    rec.mark("obsidian");
    await rec.hold(6000 + 450 - (rec.now - sceneAt));
    await moveCamera(page, { from: ZOOM_WIDE, to: ZOOM_CLOSE, focus: scene.focus, ms: PUSH_MS });
    await rec.hold(8000);
    return rec;
  },
};

/**
 * The combat window as a scene (RULES section 3): the fleets, HP bars, dice and round stamp stay;
 * the unit tables, the round log with its Roll / Assign buttons and Sound / Hide go. `visibility`,
 * not `display`: the layout and the dice's flight paths stay as in play.
 */
const BATTLE_CSS = `
  [class*="_roster_"], [class*="_rosterHold_"], [class*="_topActions_"],
  [class*="_field_"] > [class*="_center_"], [class*="_techBar_"] {
    visibility: hidden !important;
  }
`;

/** The council as a scene: the senate, the agenda and the tallies; no ballot, prompts or buttons. */
const COUNCIL_CSS = `
  [class*="_foot_"], [class*="_statusRow_"], [class*="_warn_"], [class*="_topBar_"] button,
  [class*="_topStats_"] {
    visibility: hidden !important;
  }
`;

/**
 * The Orchestra portrait's marionette strings and the slash that cuts them are hairlines at 1440p
 * that enter from off-frame and read as stray lines (RULES section 3); the trailer shows the turn
 * of the portrait without them. The game keeps them.
 */
const ORCHESTRA_CSS = `[class*="_obsidianStrings_"] { visibility: hidden !important; }`;

/** Pause after each combat step, so the window plays it out (dice, volleys, wrecks). */
const BATTLE_BEAT: Record<string, number> = { ROLL: 4200, AFB: 3200, ASSIGN: 2200, step: 900 };

/**
 * Shot 16 (and 14, the fleet flying in) - the Muaat armada moves on a Letnev fleet; the space
 * combat runs round after round in the real combat window until one side is gone.
 */
const BATTLE: CinemaShot = {
  number: 16,
  slug: "battle",
  async run(open, record) {
    const api = new Api(BACKEND_URL);
    const scene = await prepareBattle(api);
    const page = await open();
    await page.addStyleTag({ content: BATTLE_CSS });
    await settleCamera(page);
    await placeCamera(page, ZOOM_CLOSE, scene.to);
    await page.waitForTimeout(800);
    const rec = record(page);
    await rec.start();
    await rec.hold(HANDLE_MS);
    rec.mark("attack");
    await launchAttack(api, scene);
    await rec.hold(3000);
    for (let i = 0; i < 60 && rec.now < 75_000; i += 1) {
      const step = await battleStep(api, scene);
      if (step === null) break;
      await rec.hold(BATTLE_BEAT[step] ?? 900);
    }
    await rec.hold(HANDLE_MS + 1000);
    return rec;
  },
};

/**
 * Shot 41 - a table of six bots playing on their own (`e2e_server.py --bots`): the dressed
 * mid-game board, every seat a bot, recorded for a long take the edit cuts into three moments
 * (fleets moving, a technology, a combat). Nothing is driven by the harness.
 */
const BOTS_LIVE: CinemaShot = {
  number: 41,
  slug: "bots-live",
  async run(open, record) {
    const api = new Api(BACKEND_URL);
    await prepareTable(api, "The Embers of Muaat", () => undefined, { bots: true });
    const page = await open();
    await page.addStyleTag({ content: BATTLE_CSS });
    await settleCamera(page, MECATOL_POSITION);
    await placeCamera(page, ZOOM_BOTS, MECATOL_POSITION);
    const rec = record(page);
    await rec.start();
    rec.mark("bots");
    await rec.hold(BOTS_TAKE_MS);
    return rec;
  },
};

const SHOTS: CinemaShot[] = [
  BOTS_LIVE,
  BATTLE,
  ORCHESTRA,
  GALAXY,
  NOVA_SEED,
  ...HERO_SHOTS.map(heroShot),
  CONVERTER,
  COUNCIL,
  VICTORY,
];

/** Clean view, then the opening frame: medium on `focus`, or the whole galaxy without one. */
async function settleCamera(page: Page, focus: string | null = null): Promise<void> {
  await page.waitForTimeout(500);
  await ensureCleanView(page).catch(() => undefined);
  if (focus) await placeCamera(page, ZOOM_MEDIUM, focus);
  else await placeGalaxy(page, ZOOM_WIDE);
  await page.waitForTimeout(1500);
}

/** Waits out the portrait scene, then the board effect with the push-in (if any). */
async function boardEffect(
  rec: LiveRecorder,
  page: Page,
  sceneAt: number,
  boardMs: number,
  focus: string | null,
): Promise<void> {
  // The zoom switch (one heavy re-render) happens behind the portrait; the move starts with the board.
  if (focus) await armCamera(page, { from: ZOOM_MEDIUM, to: ZOOM_CLOSE, focus, ms: PUSH_MS });
  await rec.hold(sceneAt + SCENE_MS - rec.now);
  rec.mark("board");
  if (focus) await playCamera(page);
  await rec.hold(boardMs + HANDLE_MS);
  if (focus) console.log(`[cinema] ${describeCamera(await cameraDone(page))}`);
}

/**
 * Shots 05-10 and 06 - the faction pick screen, each faction's portrait emerging from the blur
 * (Step_Faction / FactionBackdrop), with the wizard's bars, list and summary out of sight. One take
 * per faction on one page; the Firmament take flips to the Obsidian through "View Obsidian".
 */
const PORTRAITS: { number: number; slug: string; faction: string; ms: number; obsidian?: boolean }[] = [
  { number: 5, slug: "portrait-muaat", faction: "The Embers of Muaat", ms: 8000 },
  { number: 7, slug: "portrait-mahact", faction: "The Mahact Gene-Sorcerers", ms: 6000 },
  { number: 8, slug: "portrait-creuss", faction: "The Ghosts of Creuss", ms: 6000 },
  { number: 9, slug: "portrait-letnev", faction: "The Barony of Letnev", ms: 6000 },
  { number: 10, slug: "portrait-l1z1x", faction: "The L1Z1X Mindnet", ms: 6000 },
  { number: 6, slug: "portrait-firmament", faction: "The Firmament", ms: 8000, obsidian: true },
];
const PORTRAIT_NUMBERS = new Set(PORTRAITS.map((p) => String(p.number)));

const PICK_SCREEN_CSS = `
  [class*="_topBar_"], [class*="_detail_"], [class*="_pickBar_"], [class*="_loreSlot_"],
  [class*="_gallery_"], [class*="_gallery_"] *,
  [role="listbox"][aria-label="Factions"], [role="listbox"][aria-label="Factions"] * {
    visibility: hidden !important;
  }
  [class*="_gallery_"] { background: none !important; backdrop-filter: none !important; }
  /* The trailer frame belongs to the figure (RULES section 3): the hidden list gives its width
     back, the portrait takes the full height (the 1792x2400 art stays sharp at 1440p), and the
     name bar goes (faction names are title cards in the edit). */
  [class*="_gallery_"], [role="listbox"][aria-label="Factions"] { display: none !important; }
  [class*="_characterZone_"] { --portrait-w: 64% !important; }
  [class*="_portraitLayer_"] { top: 0 !important; }
  [class*="_head_"] { display: none !important; }
`;

const PORTRAIT_READY = `(() => {
  const img = document.querySelector('[class*="_portraitLayer_"] img');
  return Boolean(img && img.complete && img.naturalWidth > 0);
})()`;

/**
 * Loads every portrait once before the takes: in real time the art (3-4 MB PNGs from the dev
 * server) would otherwise arrive seconds into the take and the figure would emerge late.
 */
async function warmPortraits(page: Page): Promise<void> {
  for (const shot of PORTRAITS) {
    await page.locator('[role="option"]', { hasText: shot.faction }).first().dispatchEvent("click");
    await page.waitForFunction(PORTRAIT_READY, undefined, { timeout: 30_000 });
    if (shot.obsidian) {
      await page.locator("button", { hasText: "View Obsidian" }).first().dispatchEvent("click");
      await page.waitForTimeout(500);
      await page.waitForFunction(PORTRAIT_READY, undefined, { timeout: 30_000 });
    }
  }
}

function clipName(number: number, slug: string): string {
  return `${String(number).padStart(2, "0")}-${slug}-${SUFFIX}`;
}

function report(output: string, name: string, started: number): void {
  const probe = ffprobe(output);
  saveStills(output, stillsDir(name), 12);
  console.log(
    `[cinema] ${output}: ${probe.width}x${probe.height} ${probe.fps}, ${probe.frames} frames, ` +
      `${probe.durationSec.toFixed(1)} s clip, ${((Date.now() - started) / 1000).toFixed(0)} s total`,
  );
  expect(probe.width).toBe(CAPTURE_WIDTH);
  expect(probe.height).toBe(CAPTURE_HEIGHT);
  expect(probe.fps).toBe(`${CAPTURE_FPS}/1`);
}

if (!only || only === "portraits" || PORTRAIT_NUMBERS.has(only)) {
  test("shots 05-10 faction portraits (cinema)", async () => {
    mkdirSync(OUT_DIR, { recursive: true });
    const { browser, page } = await openLivePage("/", "button");
    try {
      await page.getByRole("button", { name: "Play", exact: true }).click();
      await page.getByRole("textbox", { name: "Your name" }).fill("Trailer");
      await page.getByRole("button", { name: "Solo vs bots" }).click();
      await page.getByRole("button", { name: "Choose factions" }).click();
      await page.getByRole("listbox", { name: "Factions" }).waitFor();
      await page.addStyleTag({ content: PICK_SCREEN_CSS });
      await page.mouse.move(1, 1);
      await warmPortraits(page);
      for (const shot of PORTRAITS) {
        if (only && only !== "portraits" && String(shot.number) !== only) continue;
        const started = Date.now();
        const name = clipName(shot.number, shot.slug);
        const output = join(OUT_DIR, `${name}.mp4`);
        const rec = new LiveRecorder(page, output);
        await rec.start();
        await rec.hold(HANDLE_MS / 2);
        rec.mark("pick");
        // CSS locators, not roles: the hidden list and summary are out of the accessibility tree.
        await page.locator('[role="option"]', { hasText: shot.faction }).first().dispatchEvent("click");
        await rec.hold(shot.ms);
        if (shot.obsidian) {
          rec.mark("obsidian");
          await page.locator("button", { hasText: "View Obsidian" }).first().dispatchEvent("click");
          await rec.hold(7000);
        }
        await rec.stop();
        report(output, name, started);
      }
    } finally {
      await browser.close();
    }
  });
}

/** One take on an already open page: start, play `body`, stop, report. */
async function take(
  page: Page,
  number: number,
  slug: string,
  body: (rec: LiveRecorder) => Promise<void>,
): Promise<void> {
  const started = Date.now();
  const name = clipName(number, slug);
  const output = join(OUT_DIR, `${name}.mp4`);
  const rec = new LiveRecorder(page, output);
  await rec.start();
  await body(rec);
  await rec.stop();
  report(output, name, started);
}

/** The start menu, hover off (the OS cursor sits over the fullscreen window). */
async function openMenu(): Promise<{ browser: Awaited<ReturnType<typeof openLivePage>>["browser"]; page: Page }> {
  const opened = await openLivePage("/", "button");
  await opened.page.addStyleTag({ content: NO_POINTER_CSS });
  await opened.page.mouse.move(1, 1);
  return opened;
}

const SETUP_SHOTS = new Set(["setup", "40", "42"]);
const LIBRARY_SHOTS = new Set(["library", "43"]);

/**
 * Shots 40 and 42 - the setup wizard: "Solo vs bots" fills the table with bot seats (difficulty
 * and personality per seat), then the PAX 1.0 tile switches on with its own activation.
 */
if (!only || SETUP_SHOTS.has(only)) {
  test("shots 40 and 42 setup: bots and the PAX switch (cinema)", async () => {
    mkdirSync(OUT_DIR, { recursive: true });
    const { browser, page } = await openMenu();
    try {
      await page.getByRole("button", { name: "Play", exact: true }).dispatchEvent("click");
      await page.getByRole("textbox", { name: "Your name" }).fill(seatName(0));
      await page.waitForTimeout(800);
      if (!only || only !== "42") {
        await take(page, 40, "bot-setup", async (rec) => {
          await rec.hold(1200);
          rec.mark("solo");
          await page.getByRole("button", { name: "Solo vs bots" }).dispatchEvent("click");
          await rec.hold(1500);
          // The camera walks the bot seats; each one gets a difficulty and a personality as it
          // lands on it, so the table visibly fills with opponents.
          const personalities = ["AGGRESSIVE", "TECHNOLOGIST", "EXPANSIONIST", "DIPLOMATIC", "DEFENSIVE"];
          for (let seat = 2; seat <= 6; seat += 1) {
            const difficulty = page.getByLabel(`Player ${seat} bot difficulty level`);
            if ((await difficulty.count()) === 0) continue;
            await focusOn(page, { text: `Player ${seat}`, minWidth: 300, minHeight: 220 }, 2.1, 650);
            await difficulty.selectOption("HARD");
            await rec.hold(250);
            await page
              .getByLabel(`Player ${seat} bot personality`)
              .selectOption(personalities[seat - 2] ?? "BALANCED");
            await rec.hold(500);
          }
          // Pull back to the whole table of bots.
          await relaxFocus(page, 1400);
          await rec.hold(2000);
        });
        await clearFocus(page);
      } else {
        await page.getByRole("button", { name: "Solo vs bots" }).dispatchEvent("click");
        await page.waitForTimeout(1500);
      }
      if (!only || only !== "40") {
        // The setup's own tile: the main menu behind the wizard has one too.
        const tile = { selector: 'aside[aria-label="Game settings"] [aria-label="PAX 1.0 expansion"]' };
        await focusOn(page, tile, 1.6, 0);
        await take(page, 42, "pax-switch", async (rec) => {
          await rec.hold(800);
          await focusOn(page, tile, 3.0, 1400);
          await rec.hold(500);
          rec.mark("pax");
          await page
            .getByRole("complementary", { name: "Game settings" })
            .getByRole("switch", { name: "PAX" })
            .dispatchEvent("click");
          await rec.hold(4500);
        });
      }
    } finally {
      await browser.close();
    }
  });
}

/**
 * Shot 43 - the PAX montage in the Components library: the same component flips from the official
 * text to PAX 1.0 in place (the library's PAX chip), then the PAX decks.
 */
if (!only || LIBRARY_SHOTS.has(only)) {
  test("shot 43 PAX montage in the Components library (cinema)", async () => {
    mkdirSync(OUT_DIR, { recursive: true });
    const { browser, page } = await openMenu();
    try {
      await page.getByRole("button", { name: "Components", exact: true }).dispatchEvent("click");
      const dialog = page.getByRole("dialog");
      await dialog.waitFor();
      // `ToggleChip`: a button with `aria-pressed`.
      const paxChip = dialog.getByRole("button", { name: /PAX 1\.0/ }).first();
      const section = (label: string) =>
        dialog
          .getByRole("navigation", { name: "Component categories" })
          .getByRole("button", { name: new RegExp(`^${label}`) });
      const setPax = async (on: boolean) => {
        const pressed = (await paxChip.getAttribute("aria-pressed")) === "true";
        if (pressed !== on) await paxChip.dispatchEvent("click");
      };

      const DIALOG = '[role="dialog"]';
      const reset = () => clearFocus(page);

      // One unit upgrade flips from the official card to PAX 1.0 in place: the camera holds the
      // card, the dialog's scroll is pinned so only the card's own text changes.
      const flip = async (card: string, slug: string) => {
        await reset();
        await setPax(false);
        await section("Technologies").dispatchEvent("click");
        await page.waitForTimeout(1200);
        await dialog.getByText(card, { exact: true }).first().scrollIntoViewIfNeeded();
        await page.waitForTimeout(500);
        const target = { text: card, within: DIALOG, minWidth: 320, minHeight: 90 };
        await focusOn(page, target, 2.6, 0);
        await pinOnScreen(page, card, DIALOG);
        await take(page, 43, slug, async (rec) => {
          await rec.hold(1800);
          rec.mark("pax");
          await setPax(true);
          await rec.hold(900);
          // The PAX text is longer: re-frame the grown card.
          await focusOn(page, target, 2.4, 700);
          await rec.hold(2600);
        });
        await unpin(page);
      };
      await flip("Space Dock II", "pax-spacedock");
      await flip("Infantry II", "pax-infantry");

      // The decks: the sidebar counts jump when PAX switches on (60 agendas, the PAX relic deck).
      await reset();
      await setPax(false);
      await section("Agendas").dispatchEvent("click");
      await page.waitForTimeout(1200);
      const nav = { selector: `${DIALOG} nav[aria-label="Component categories"]` };
      await focusOn(page, nav, 2.4, 0);
      await take(page, 43, "pax-decks", async (rec) => {
        await rec.hold(1500);
        rec.mark("pax");
        await setPax(true);
        await rec.hold(3500);
      });

      // A PAX-only relic unit: Tyrant's Lament.
      await reset();
      await section("Relics").dispatchEvent("click");
      await page.waitForTimeout(1500);
      await dialog.getByText("Tyrant's Lament", { exact: true }).first().scrollIntoViewIfNeeded();
      await page.waitForTimeout(500);
      const tyrant = {
        text: "Tyrant's Lament",
        within: DIALOG,
        minWidth: 220,
        minHeight: 200,
        maxWidth: 520,
      };
      // A narrow relic card (~260 x 280 CSS px): it needs a deep zoom to fill the frame.
      await focusOn(page, tyrant, 3.0, 0);
      await take(page, 43, "pax-tyrant", async (rec) => {
        await rec.hold(600);
        await focusOn(page, tyrant, 3.4, 3600);
        await rec.hold(600);
      });
    } finally {
      await browser.close();
    }
  });
}

const selected = SHOTS.filter((shot) => !only || String(shot.number) === only);
if (
  selected.length === 0 &&
  only !== "portraits" &&
  !PORTRAIT_NUMBERS.has(only ?? "") &&
  !SETUP_SHOTS.has(only ?? "") &&
  !LIBRARY_SHOTS.has(only ?? "")
) {
  throw new Error(`cinema: SHOT="${only ?? ""}" matches none of ${SHOTS.map((s) => s.number).join(", ")}`);
}

test.describe.configure({ mode: "serial" });

for (const shot of selected) {
  test(`shot ${shot.number} ${shot.slug} (cinema)`, async () => {
    mkdirSync(OUT_DIR, { recursive: true });
    const name = clipName(shot.number, shot.slug);
    const output = join(OUT_DIR, `${name}.mp4`);
    const started = Date.now();
    let browserClose: (() => Promise<void>) | null = null;
    try {
      const rec = await shot.run(
        async () => {
          const { browser, page } = await openLivePage();
          browserClose = () => browser.close();
          await dismissTutorial(page);
          await installCaptureCss(page, true);
          await page.addStyleTag({ content: NO_POINTER_CSS });
          // A decision window (bots acting, a hero's combat) blocks H; the capture CSS pins the
          // clean view regardless, so a refused toggle is logged, not fatal.
          await pressCleanView(page).catch((error: unknown) => {
            console.log(`[cinema] H refused, clean view pinned by CSS: ${String(error)}`);
          });
          // Hit-tests nothing now, so whatever the cursor hovered gets its mouseleave.
          await page.mouse.move(1, 1);
          return page;
        },
        (page) => new LiveRecorder(page, output),
      );
      await rec.stop();
      report(output, name, started);
    } finally {
      const close = browserClose as (() => Promise<void>) | null;
      if (close) await close();
    }
  });
}
