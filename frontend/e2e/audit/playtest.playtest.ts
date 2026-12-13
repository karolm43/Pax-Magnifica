/*
 * T-0344 — the agent playtest harness: watch full all-bot games in the real UI.
 *
 * For each selected game: create it through the API with every seat BOT (the playtest backend
 * runs `--bots`), open `/game`, skip the intro if shown, then poll the activity feed's
 * `current_seq` every 250 ms. Whenever the seq changes and has been stable for 400 ms (3 s at
 * the very most), save a 1920x1080 screenshot `fuzz_reports/playtest/<game>/<seq:06d>.png`
 * plus a sidecar `<seq:06d>.json` (seq, game, seed, phase, round, active seat, last activity,
 * console errors since the previous shot, viewport). Every 10th shot is also taken at
 * 1366x768 (`<seq:06d>__1366.png`, no sidecar of its own).
 *
 * Stops on: a winner (each Victory stage is photographed as `<seq:06d>__end.png`,
 * `<seq:06d>__end2.png`, ... + sidecars, waiting for the stage's advance button),
 * the VP threshold reached, a stall
 * (no seq change for 180 s -> `STALL.json` with the last seq and shot), or the time budget
 * (`PLAYTEST_MINUTES`, default 90 per game). Console errors are RECORDED in the sidecars, never
 * failed on: findings are data for the later review (T-0345), only a harness crash fails.
 *
 * Two harness-only extras (T-0445): before each screenshot (once more right after the Loading
 * overlay clears) the harness clicks "Begin the Strategy Phase" when that finished-setup screen
 * is showing, so the shots show the game table instead of hundreds of identical setup frames;
 * and every page response with status >= 400 is RECORDED as `failedRequests` in the sidecar
 * (`{method, url (path + query), status, detail}`, the server's `detail` cut to 300 chars), so a
 * bare console 422/404 can be traced to the request that failed.
 *
 * Honest frames (T-0501): a shot is taken only after the seq has been stable AND no
 * animation is running any more (2 s cap); after every click the pointer is parked on a
 * verified tooltip-free point; state/activity are fetched BEFORE the screenshot and the
 * seq is re-checked after it (one re-shoot if it moved), so each sidecar describes the
 * state its PNG shows. Sidecars also carry `pendingWindow` (window type or null),
 * `pendingOffers` + `myOffers` (counts; "mine" = the viewer/active seat) and
 * `reactionPause` (key or null).
 *
 * `PLAYTEST_GAMES=official-6p,official-4p,pax-6p,pax-3p` selects games (default: all four).
 * The `.playtest.ts` suffix keeps this file out of the windows sweep's audit glob (and out of
 * the default e2e glob), so only `playwright.playtest.config.ts` ever collects it.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { test, expect, type Page } from "@playwright/test";
import { watchErrors } from "../fixtures";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, "../../..");
const OUT_ROOT = path.join(REPO, "fuzz_reports", "playtest");

const VIEWPORT = { width: 1920, height: 1080 } as const;
const ALT_VIEWPORT = { width: 1366, height: 768 } as const;
const POLL_MS = 250;
const STABLE_MS = 400;
const STABLE_MAX_MS = 3_000;
const STALL_MS = 180_000;

type GameSpec = {
  id: string;
  players: number;
  pax: boolean;
  seed: number;
};

const GAMES: GameSpec[] = [
  { id: "official-6p", players: 6, pax: false, seed: 340_601 },
  { id: "official-4p", players: 4, pax: false, seed: 340_401 },
  { id: "pax-6p", players: 6, pax: true, seed: 340_602 },
  { id: "pax-3p", players: 3, pax: true, seed: 340_301 },
];

function selectedGames(): GameSpec[] {
  const raw = process.env.PLAYTEST_GAMES?.trim();
  if (!raw) return GAMES;
  const wanted = raw.split(",").map((token) => token.trim()).filter(Boolean);
  const unknown = wanted.filter((id) => !GAMES.some((game) => game.id === id));
  if (unknown.length > 0) {
    throw new Error(
      `PLAYTEST_GAMES: unknown game(s) ${unknown.join(", ")} (known: ${GAMES.map((g) => g.id).join(", ")})`,
    );
  }
  return GAMES.filter((game) => wanted.includes(game.id));
}

function budgetMs(): number {
  const raw = process.env.PLAYTEST_MINUTES?.trim();
  const minutes = raw ? Number.parseFloat(raw) : 90;
  if (!Number.isFinite(minutes) || minutes <= 0) {
    throw new Error(`PLAYTEST_MINUTES must be a positive number, got ${JSON.stringify(raw)}`);
  }
  return Math.round(minutes * 60_000);
}

/* ------------------------------------------------------------------ API bodies --------------- */

type ActivityBody = {
  kind: string;
  action: string;
  actor_id: string | null;
  target_id: string | null;
  subject: string | null;
  detail: string | null;
};

type ActivityFeedBody = {
  current_seq: number | null;
  entries: {
    seq: number;
    is_current: boolean;
    activity: ActivityBody;
  }[];
};

type StateBody = {
  state: {
    phase: string;
    round_number: number;
    active_player_id: string | null;
    winner_id: string | null;
    vps_to_win: number;
    players: Record<string, { victory_points: number }>;
    // T-0501 sidecar window/offer fields, read from the raw GameState (`/bot/state`):
    // the open timing window's type, every pending offer's decider, the reaction pause key.
    pending_window?: { window_type: string } | null;
    pending_offers?: { player_id: string }[];
    reaction_pause?: { key: string } | null;
  };
};

type LastActivity = {
  kind: string;
  /** Composed from the structured entry: the activity route carries no prose text field. */
  text: string;
  action: string;
  actorId: string | null;
  targetId: string | null;
  subject: string | null;
  detail: string | null;
};

function lastActivityOf(feed: ActivityFeedBody | null): LastActivity | null {
  if (feed === null || feed.entries.length === 0) return null;
  const entry = feed.entries.find((item) => item.is_current) ?? feed.entries[feed.entries.length - 1];
  const activity = entry.activity;
  const text = [activity.action, activity.subject, activity.detail].filter(Boolean).join(" ");
  return {
    kind: activity.kind,
    text: text || activity.kind,
    action: activity.action,
    actorId: activity.actor_id,
    targetId: activity.target_id,
    subject: activity.subject,
    detail: activity.detail,
  };
}

async function fetchActivity(page: Page): Promise<ActivityFeedBody | null> {
  const response = await page.request.get("/bot/history/activity");
  if (!response.ok()) return null;
  return (await response.json()) as ActivityFeedBody;
}

async function fetchState(page: Page): Promise<StateBody["state"] | null> {
  const response = await page.request.get("/bot/state");
  if (!response.ok()) return null;
  return ((await response.json()) as StateBody).state;
}

/** T-0501 sidecar window/offer facts from one fetched state (null state -> empty defaults). */
function windowFieldsOf(state: StateBody["state"] | null) {
  const offers = state?.pending_offers ?? [];
  return {
    pendingWindow: state?.pending_window?.window_type ?? null,
    pendingOffers: offers.length,
    // The viewer seat in this local all-bot table follows the active player (web-data
    // projection with no explicit viewer), so "my" offers are the active seat's offers.
    myOffers:
      state?.active_player_id == null
        ? 0
        : offers.filter((offer) => offer.player_id === state.active_player_id).length,
    reactionPause: state?.reaction_pause?.key ?? null,
  };
}

/**
 * T-0501: wait until no CSS/WAAPI animation is running (entry fade-ins done), capped at 2 s
 * so a perpetual idle animation can never stall the harness. Best effort: a timeout (or a
 * page already gone) just shoots the frame as it is.
 */
async function waitForAnimationsSettled(page: Page): Promise<void> {
  await page
    .waitForFunction(
      () => document.getAnimations().every((animation) => animation.playState !== "running"),
      null,
      { timeout: 2_000 },
    )
    .catch(() => undefined);
}

/**
 * T-0501: park the pointer on a neutral point after a click, so no planet/unit tooltip is
 * left hanging over later shots. Candidate points are verified with `elementFromPoint`:
 * the point under the pointer must not belong to a tooltip trigger (a planet circle, a map
 * object, a `[data-tooltip]` or a `[title]` element). Best effort only - never fails a run.
 */
async function parkMouse(page: Page): Promise<void> {
  try {
    const size = page.viewportSize() ?? VIEWPORT;
    const candidates: [number, number][] = [
      [8, 8],
      [size.width - 8, 8],
      [8, size.height - 8],
      [size.width - 8, size.height - 8],
      [Math.floor(size.width / 2), 8],
      [8, Math.floor(size.height / 2)],
    ];
    for (const [x, y] of candidates) {
      await page.mouse.move(x, y);
      const clear = await page
        .evaluate(
          ([cx, cy]) => {
            const el = document.elementFromPoint(cx, cy);
            if (el === null) return true;
            return (
              el.closest("[data-planet-circle], [data-map-object], [data-tooltip], [title]") ===
              null
            );
          },
          [x, y],
        )
        .catch(() => false);
      if (clear) return;
    }
    // No verified-neutral point (the UI covers every corner): rest on the first one anyway,
    // moving off the clicked element still drops its hover tooltip.
    await page.mouse.move(candidates[0][0], candidates[0][1]);
  } catch {
    // Best effort: the next shot retries parking after its own click.
  }
}

/** One failed page request (T-0445), recorded per shot in the sidecar's `failedRequests`. */
type FailedRequest = {
  method: string;
  /** Path + query only (no host), so sidecars stay machine-independent. */
  url: string;
  status: number;
  /** The JSON body's `detail` (stringified when not a string), cut to 300 chars, else null. */
  detail: string | null;
};

/** Path + query of a URL with every `*token*` query parameter's value redacted (T-0445 review). */
function redactedPathAndQuery(rawUrl: string): string {
  try {
    const parsed = new URL(rawUrl);
    for (const key of [...parsed.searchParams.keys()]) {
      if (key.toLowerCase().includes("token")) parsed.searchParams.set(key, "REDACTED");
    }
    return `${parsed.pathname}${parsed.search}`;
  } catch {
    return rawUrl.replace(/([?&][^=&\s#]*token[^=&\s#]*=)[^&\s#]*/gi, "$1REDACTED");
  }
}

/**
 * Watch page responses and collect every status >= 400 with its server `detail` (T-0445).
 * The record is pushed synchronously (so a drain can never miss it); only `detail` is filled in
 * when the async body read arrives. `settled()` awaits those pending body reads (bounded 3 s)
 * and must be awaited before draining, or a failure would land in the next shot's sidecar.
 */
function watchFailedRequests(page: Page): {
  failed: FailedRequest[];
  settled: () => Promise<void>;
} {
  const failed: FailedRequest[] = [];
  const pending = new Set<Promise<void>>();
  page.on("response", (response) => {
    const status = response.status();
    if (status < 400) return;
    const record: FailedRequest = {
      method: response.request().method(),
      url: redactedPathAndQuery(response.url()),
      status,
      detail: null,
    };
    failed.push(record);
    const read = (async () => {
      try {
        const body = JSON.parse(await response.text()) as { detail?: unknown };
        if (typeof body?.detail === "string") {
          record.detail = body.detail.slice(0, 300);
        } else if (body?.detail !== undefined && body?.detail !== null) {
          record.detail = JSON.stringify(body.detail).slice(0, 300);
        }
      } catch {
        record.detail = null;
      }
    })();
    pending.add(read);
    void read.finally(() => pending.delete(read));
  });
  const settled = async (): Promise<void> => {
    if (pending.size === 0) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const timeout = new Promise<void>((resolve) => {
      timer = setTimeout(resolve, 3_000);
    });
    await Promise.race([Promise.allSettled([...pending]), timeout]);
    if (timer !== undefined) clearTimeout(timer);
  };
  return { failed, settled };
}

/* ------------------------------------------------------------------------ harness ------------ */

const seqName = (seq: number): string => `${String(seq).padStart(6, "0")}`;

async function runGame(page: Page, game: GameSpec): Promise<void> {
  const outDir = path.join(OUT_ROOT, game.id);
  fs.mkdirSync(outDir, { recursive: true });
  const errors = watchErrors(page);
  let errorCursor = 0;
  const drainErrors = (): string[] => {
    const drained = errors.slice(errorCursor);
    errorCursor = errors.length;
    return drained;
  };
  const failedWatch = watchFailedRequests(page);
  let failedCursor = 0;
  const drainFailedRequests = async (): Promise<FailedRequest[]> => {
    await failedWatch.settled();
    const drained = failedWatch.failed.slice(failedCursor);
    failedCursor = failedWatch.failed.length;
    return drained;
  };

  // T-0445: the finished-setup overlay ("Public objectives" + Begin the Strategy Phase) stays up
  // until a human clicks the button, so the harness clicks it like one. Best effort only: a
  // missing/hidden button (the common case) is a no-op and never fails the run.
  const dismissSetupScreen = async (seq: number | null): Promise<void> => {
    const button = page.getByRole("button", { name: "Begin the Strategy Phase" });
    try {
      if (!(await button.isVisible())) return;
      await button.click({ timeout: 3_000 });
      await parkMouse(page);
      await button.waitFor({ state: "hidden", timeout: 3_000 }).catch(() => undefined);
      console.log(`[playtest] ${game.id} dismissed the setup screen at seq=${seq ?? "?"}`);
    } catch {
      // Best effort: the next shot retries.
    }
  };

  // Every seat BOT; the seeded setup makes the game reproducible. NOTE: `random_map` always
  // builds the 6-player layout (`core.map_string.random_map_string`), so the 4p/3p games
  // below run on a 6-player map.
  const created = await page.request.post("/bot/game/new", {
    data: {
      players: Array.from({ length: game.players }, () => ({
        control_type: "BOT",
        difficulty: "EASY",
      })),
      pax: game.pax,
      random_map: true,
      seed: game.seed,
    },
  });
  expect(created.ok(), `POST /bot/game/new for ${game.id}: ${await created.text()}`).toBe(true);

  // Photograph the game at rest: skip intro/replay cinematics and the tour tips.
  await page.addInitScript(() => {
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem("ti4_settings", JSON.stringify({ ...current, adminFastMode: true }));
    localStorage.setItem("tutorial:tips-off", "1");
  });
  await page.setViewportSize({ ...VIEWPORT });
  await page.goto("/game");
  // Click the intro's Skip button when one is offered (bounded: this is a best effort),
  // then park the pointer so no tooltip hangs over the first shots (T-0501).
  await page
    .getByRole("button", { name: "Skip", exact: true })
    .click({ timeout: 3_000 })
    .then(() => parkMouse(page))
    .catch(() => undefined);
  // Wait for the table's Loading overlay to clear (like windows.audit.ts), so the first
  // shot is the table itself, not the spinner.
  await page
    .waitForFunction(() => document.querySelector("[aria-label='Loading']") === null, null, {
      timeout: 20_000,
    })
    .catch(() => undefined);
  await dismissSetupScreen((await fetchActivity(page).catch(() => null))?.current_seq ?? null);

  const startedAt = Date.now();
  const deadline = startedAt + budgetMs();
  let candidateSeq: number | null = null;
  let candidateSince = startedAt;
  let lastChangeAt = startedAt;
  let lastShotSeq: number | null = null;
  let lastShotPath: string | null = null;
  let shots = 0;

  // `endStage` 0 = the seq's main shot; 1..n = the Victory stages (`__end`, `__end2`, ...).
  const shoot = async (
    seq: number,
    viewport: typeof VIEWPORT | typeof ALT_VIEWPORT,
    alt: boolean,
    count = true,
    endStage = 0,
  ): Promise<void> => {
    const fileFor = (shotSeq: number): string =>
      alt
        ? `${seqName(shotSeq)}__1366.png`
        : endStage > 0
          ? `${seqName(shotSeq)}__end${endStage === 1 ? "" : endStage}.png`
          : `${seqName(shotSeq)}.png`;
    if (!alt) await dismissSetupScreen(seq);
    // T-0501: settled frames only - entry animations must be over before the shutter.
    await waitForAnimationsSettled(page);
    // T-0501: read state/activity BEFORE the screenshot, so the sidecar describes the same
    // state the PNG shows; if the seq moved during the shot, re-shoot exactly once.
    let state = alt ? null : await fetchState(page);
    let feed = alt ? null : await fetchActivity(page);
    let shotSeq = feed?.current_seq ?? seq;
    let pngPath = path.join(outDir, fileFor(shotSeq));
    await page.screenshot({ path: pngPath });
    if (alt) return;
    const feedAfter = await fetchActivity(page).catch(() => null);
    if (feedAfter?.current_seq != null && feedAfter.current_seq !== shotSeq) {
      fs.rmSync(pngPath, { force: true });
      state = await fetchState(page);
      feed = feedAfter;
      shotSeq = feedAfter.current_seq;
      pngPath = path.join(outDir, fileFor(shotSeq));
      await waitForAnimationsSettled(page);
      await page.screenshot({ path: pngPath });
    }
    if (count) shots += 1;
    lastShotSeq = shotSeq;
    lastShotPath = pngPath;
    const vpReached =
      state !== null &&
      state.vps_to_win > 0 &&
      Object.values(state.players).some((player) => player.victory_points >= state.vps_to_win);
    const drainedFailedRequests = await drainFailedRequests();
    const sidecar = {
      seq: shotSeq,
      game: game.id,
      seed: game.seed,
      pax: game.pax,
      players: game.players,
      phase: state?.phase ?? null,
      round: state?.round_number ?? null,
      activeSeat: state?.active_player_id ?? null,
      winnerId: state?.winner_id ?? null,
      vpReached,
      endScreen: endStage > 0,
      ...windowFieldsOf(state),
      lastActivity: lastActivityOf(feed),
      consoleErrors: drainErrors(),
      failedRequests: drainedFailedRequests,
      viewport: { ...viewport },
    };
    const sidecarName =
      endStage > 0
        ? `${seqName(shotSeq)}__end${endStage === 1 ? "" : endStage}.json`
        : `${seqName(shotSeq)}.json`;
    fs.writeFileSync(path.join(outDir, sidecarName), JSON.stringify(sidecar, null, 2));
    console.log(
      `[playtest] ${game.id} shot ${shots} seq=${shotSeq} phase=${sidecar.phase ?? "?"} ` +
        `round=${sidecar.round ?? "?"} errors=${sidecar.consoleErrors.length} ` +
        `failed=${sidecar.failedRequests.length}`,
    );
  };

  while (Date.now() < deadline) {
    const feed = await fetchActivity(page).catch(() => null);
    const now = Date.now();
    const seq = feed?.current_seq ?? null;
    if (seq !== null && seq !== candidateSeq) {
      candidateSeq = seq;
      candidateSince = now;
      lastChangeAt = now;
    }

    const stableFor = now - lastChangeAt;
    const waitingFor = now - candidateSince;
    const settled =
      candidateSeq !== null &&
      candidateSeq !== lastShotSeq &&
      (stableFor >= STABLE_MS || waitingFor >= STABLE_MAX_MS);
    if (settled && candidateSeq !== null) {
      await shoot(candidateSeq, VIEWPORT, false);
      if (shots % 10 === 0) {
        await page.setViewportSize({ ...ALT_VIEWPORT });
        await page.waitForTimeout(POLL_MS);
        await shoot(candidateSeq, ALT_VIEWPORT, true);
        await page.setViewportSize({ ...VIEWPORT });
        await page.waitForTimeout(POLL_MS);
      }
      const state = await fetchState(page).catch(() => null);
      const vpReached =
        state !== null &&
        state.vps_to_win > 0 &&
        Object.values(state.players).some((player) => player.victory_points >= state.vps_to_win);
      if (state?.winner_id != null || vpReached) {
        // T-0501: the end shots wait for the Victory screen itself - stage 1 is photographed
        // only once its Continue button is rendered (the winner line/VP/Continue appear
        // seconds after the state flips), and each following stage is shot after clicking
        // its advance button: Continue (triumph) -> "Read the epilogue" (vote; the bots
        // vote on open, so the verdict button follows by itself) -> Skip (chronicle, whose
        // crawl would otherwise hold the "Final standings" button for a long while). The
        // summary stage has no advance button and ends the sequence. Every wait is bounded
        // and best-effort: a stage that never renders still leaves the shots taken so far.
        const dialog = page.getByRole("dialog", { name: "Victory" });
        const waitVisible = async (
          locator: ReturnType<typeof dialog.getByRole>,
          timeout: number,
        ): Promise<boolean> =>
          locator
            .waitFor({ state: "visible", timeout })
            .then(() => true)
            .catch(() => false);
        const clickWhenVisible = async (name: string, timeout: number): Promise<boolean> => {
          const button = dialog.getByRole("button", { name });
          if (!(await waitVisible(button, timeout))) return false;
          await button.click({ timeout: 3_000 }).catch(() => undefined);
          await parkMouse(page);
          return true;
        };
        await waitVisible(dialog.getByRole("button", { name: "Continue" }), 15_000);
        await shoot(candidateSeq, VIEWPORT, false, false, 1);
        let endStage = 1;
        if (await clickWhenVisible("Continue", 3_000)) {
          endStage += 1;
          // Vote stage when the table has voters (the triumph Continue led there); without
          // voters the same click lands on the chronicle instead. The bots vote on open,
          // so the verdict's advance button follows by itself - shoot the vote stage as
          // soon as it is up, then click through.
          const voteIsUp = await waitVisible(
            dialog.getByRole("heading", { name: "How was this victory won?" }),
            3_000,
          );
          let onChronicle = !voteIsUp;
          if (voteIsUp) {
            await shoot(candidateSeq, VIEWPORT, false, false, endStage);
            onChronicle = await clickWhenVisible("Read the epilogue", 15_000);
            if (onChronicle) endStage += 1;
          }
          if (onChronicle) {
            // Chronicle (epilogue crawl): shoot it mid-crawl, then Skip to the summary.
            await shoot(candidateSeq, VIEWPORT, false, false, endStage);
            if (await clickWhenVisible("Skip", 3_000)) {
              endStage += 1;
              await shoot(candidateSeq, VIEWPORT, false, false, endStage);
            }
          }
        }
        console.log(
          `[playtest] ${game.id} finished: winner=${state.winner_id ?? "?"} ` +
            `reason=${vpReached ? "vp-threshold" : "game-over"} seq=${candidateSeq} shots=${shots}`,
        );
        return;
      }
      continue;
    }

    if (now - lastChangeAt >= STALL_MS && candidateSeq !== null) {
      const shotName = lastShotPath === null ? null : path.basename(lastShotPath);
      fs.writeFileSync(
        path.join(outDir, "STALL.json"),
        JSON.stringify(
          {
            seq: candidateSeq,
            lastShot: shotName,
            shots,
            stalledForMs: now - lastChangeAt,
            game: game.id,
            seed: game.seed,
          },
          null,
          2,
        ),
      );
      console.log(`[playtest] ${game.id} STALLED at seq=${candidateSeq} after ${shots} shots`);
      return;
    }

    await page.waitForTimeout(POLL_MS);
  }
  console.log(
    `[playtest] ${game.id} time budget reached: seq=${candidateSeq ?? "?"} shots=${shots}`,
  );
}

/* --------------------------------------------------------------------- registration ---------- */

test.describe.configure({ mode: "serial" });

for (const game of selectedGames()) {
  test(`playtest ${game.id}`, async ({ page }) => {
    await runGame(page, game);
  });
}
