/*
 * T-0748 — visual approval baselines for every official decision-window kind.
 *
 * One test per key in the local-only, git-ignored `saves/official/index.json` (`npm run
 * e2e:visual:fixtures`; one local save per kind, the smallest variant from
 * `fuzz_reports/windows/official/index.json`; the six keys that all render the legacy Game setup
 * dialog share one fixture, `setup=CUSTODIANS`). Fixture saves and baselines are never committed.
 * Each test loads its save
 * into the isolated E2E backend (`POST /bot/saves/load`), opens the table with `page.goto("/game")`
 * the same way `e2e/audit/windows.audit.ts` does, waits for the primary window/surface to render
 * and stop moving, and compares that ELEMENT at the 2560x1440 viewport against
 * `__baselines__/<kind-slug>.png`:
 *
 *   npm run e2e:visual            — compare; only changed windows fail (diff images in the HTML
 *                                    report and `fuzz_reports/visual/test-results/`)
 *   npm run e2e:visual:approve    — accept the current shots as the new baselines (also writes
 *                                    the gallery sidecars and prunes orphan baselines)
 *
 * Stability: the seeded backend freezes `now` (`scripts/e2e_server.py`), the browser context
 * skips the intro/tour (`adminFastMode`, `tips-off`), seeds `Math.random`, and sets
 * `reducedMotion: "reduce"`; Playwright `animations: "disabled"` stops CSS motion; every sibling
 * along the ancestor chain (map, other windows, HUD chrome) is hidden with `visibility: hidden`
 * before the surface's own images are decoded and its rect settles, so the element is captured on
 * a neutral background; every ticking display is masked: the chess clock
 * (`[data-testid="chess-clock"]`) and the reaction/held-play countdown
 * (`[aria-label="Seconds left"]`). Broad markers (`pendingStrategy`, `pendingOffers=research`)
 * must match exactly one visible element. Playwright's own stable-screenshot wait covers the rest.
 *
 * Tolerance: `maxDiffPixels: 50` (absolute, not a ratio of the element). The locked headless
 * Chromium renders byte-identical shots in our runs, so 50 px only absorbs stray AA noise; any
 * visible change such as a recoloured button (hundreds to thousands of pixels) still fails.
 * Fresh clone: `npm run e2e:visual:fixtures` then `npm run e2e:visual:approve` once; an absent
 * fixture index reports summary status `no-fixtures` and missing baselines fail as changed — never green.
 *
 * The audit sweep and the visual approval run share their marker map via `../audit/windowChecks`
 * (`markerFor`, `PRIORITY`, `primarySegment`); only the stable-rect settle is copied because
 * `windows.audit.ts` exports nothing.
 */
import fs from "node:fs";
import path from "node:path";
import { test as base, expect, type BrowserContext, type Locator, type Page } from "@playwright/test";
import { watchErrors } from "../fixtures";
import {
  markerFor,
  primarySegment,
  reactionBannerMarker,
  type Marker,
} from "../audit/windowChecks";
import { BASELINES, readFixtures, slugFor } from "./visualFixtures.mjs";

const FRONTEND_PORT = Number(process.env.E2E_FRONTEND_PORT || 5273);
const BASE_URL = `http://localhost:${FRONTEND_PORT}`;

const VIEWPORT = { width: 2560, height: 1440 } as const;
const MARKER_TIMEOUT_MS = 20_000;
const SETTLE_TIMEOUT_MS = 12_000;
const SETTLE_INTERVAL_MS = 250;
const MAX_DIFF_PIXELS = 50;

const snapshots = readFixtures();

/* ---------------------------------------------------------------- surface marker ------------- */

/**
 * The window/surface locator for a fixture key. Falls back for the three primary kinds whose
 * `markerFor` is `null` in the shared marker map: a generic reaction timing window renders the Reaction
 * banner, a generic offer renders its DecisionFrame, and a research offer is the battle center
 * column inside the combat scene (or the Technology research overlay).
 */
function surfaceMarker(key: string): Marker {
  const segment = primarySegment(key);
  const marker = segment === null ? null : markerFor(segment);
  if (marker !== null) return marker;
  if (key.startsWith("pendingWindow=REACTION")) {
    return { selector: reactionBannerMarker("Reaction window"), text: null };
  }
  if (key.startsWith("pendingOffers=generic")) {
    return { selector: "[data-decision-zone][aria-label^='Decision:']", text: null };
  }
  if (key.startsWith("pendingOffers=research")) {
    return {
      selector:
        "[data-fullscreen-overlay][aria-label*='combat:'], [data-fullscreen-overlay][aria-label='Technology research']",
      text: null,
    };
  }
  throw new Error(`visual fixtures: no surface marker for "${key}"`);
}

/* ---------------------------------------------------------------- browser harness --------------- */

// One browser context for the whole file (one worker): the dev server's modules stay cached, while
// every save still reloads `/game` into a clean document. Created in `beforeAll`; not serial mode,
// so one changed window never skips the remaining comparisons.
let sharedContext: BrowserContext | null = null;
let sharedPage: Page | null = null;
let pageErrors: string[] = [];

base.beforeAll(async ({ browser }) => {
  sharedContext = await browser.newContext({
    baseURL: BASE_URL,
    viewport: VIEWPORT,
    reducedMotion: "reduce",
  });
  await sharedContext.addInitScript(() => {
    // Photograph the window at rest: skip the intro/replay cinematics and the tour.
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem("ti4_settings", JSON.stringify({ ...current, adminFastMode: true }));
    localStorage.setItem("tutorial:tips-off", "1");
    // Fixed seed: map FX layers draw random decorative marks on mount; a deterministic PRNG keeps
    // the pixels around the window's clipped edges identical on every run.
    let seed = 0x9e3779b9;
    Math.random = () => {
      seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  });
  sharedPage = await sharedContext.newPage();
  pageErrors = watchErrors(sharedPage);
  // Warm the dev server's module graph once, outside the timed tests.
  await sharedPage.goto("/game");
});

base.afterAll(async () => {
  await sharedContext?.close();
  sharedContext = null;
  sharedPage = null;
});

/**
 * Opens the saved game in the table. Hard failures only: a failed POST, a missing `/web-data`,
 * a Loading screen that never clears or a missing decision window fails the test.
 */
async function openTable(page: Page, file: string): Promise<void> {
  const response = await page.request.post("/bot/saves/load", { data: { name: file } });
  if (!response.ok()) {
    throw new Error(
      `POST /bot/saves/load for ${file} failed: ${response.status()} ${(await response.text()).slice(0, 300)}`,
    );
  }
  await Promise.all([
    page.waitForResponse((candidate) => candidate.url().includes("/web-data") && candidate.ok(), {
      timeout: 40_000,
    }),
    page.goto("/game"),
  ]);
  await page.waitForFunction(() => document.querySelector("[aria-label='Loading']") === null, null, {
    timeout: 20_000,
  });
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
}

/** Ported marker matching from `windows.audit.ts` `inspectWindows`: visible element + text. */
function surfaceMatches(page: Page, marker: Marker): Locator {
  let locator = page.locator(marker.selector).filter({ visible: true });
  if (marker.text !== null) locator = locator.filter({ hasText: marker.text });
  return locator;
}

/**
 * Broad markers match a whole family (any phase window / dialog for `pendingStrategy`; the combat
 * scene or the research overlay for `pendingOffers=research`), so require exactly one visible
 * match instead of silently taking `.first()`.
 */
function isBroadMarker(key: string): boolean {
  const segment = primarySegment(key) ?? "";
  return segment.startsWith("pendingStrategy=") || segment.startsWith("pendingOffers=research");
}

/**
 * Hard wait for the per-kind surface marker (visible and, when given, containing its text); broad
 * markers must resolve to exactly one visible element.
 */
async function waitForSurface(page: Page, marker: Marker, key: string): Promise<Locator> {
  const matches = surfaceMatches(page, marker);
  const locator = matches.first();
  try {
    await locator.waitFor({ state: "visible", timeout: MARKER_TIMEOUT_MS });
  } catch (error) {
    throw new Error(
      `visual surface for "${key}" did not appear within ${MARKER_TIMEOUT_MS} ms: ${(error as Error).message}`,
    );
  }
  if (isBroadMarker(key)) {
    // Count distinct visible surfaces: the broad selector can match the same window twice through
    // nesting (the strategy `role=dialog` and the `[data-phase-window]` shell inside it) or a
    // dormant zero-box shell, so keep non-empty matches not contained in another match and require
    // exactly one root.
    const roots = await matches.evaluateAll((elements) => {
      const withBox = elements.filter((element) => {
        const rect = element.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
      });
      return withBox.filter(
        (element) => !withBox.some((other) => other !== element && other.contains(element)),
      ).length;
    });
    expect(
      roots,
      `broad surface marker for "${key}" must match exactly one visible surface root`,
    ).toBe(1);
  }
  return locator;
}

type Box = { x: number; y: number; width: number; height: number };

/**
 * Minimal settle ported from `windows.audit.ts:1380-1404`: wait until the visible surface's rect
 * stops moving (two consecutive equal rounded rects 250 ms apart) or fail.
 */
async function settleRect(page: Page, locator: Locator, key: string): Promise<Box> {
  const deadline = Date.now() + SETTLE_TIMEOUT_MS;
  let previous = "";
  let stable = 0;
  let last: Box | null = null;
  while (Date.now() < deadline) {
    const box = await locator.boundingBox();
    if (box !== null) {
      last = box;
      const current = `${Math.round(box.x)},${Math.round(box.y)},${Math.round(box.width)}x${Math.round(box.height)}`;
      if (current === previous) {
        stable += 1;
        if (stable >= 2) return box;
      } else {
        stable = 0;
        previous = current;
      }
    } else {
      stable = 0;
      previous = "";
    }
    await page.waitForTimeout(SETTLE_INTERVAL_MS);
  }
  const rect = last === null ? "none" : `${Math.round(last.x)},${Math.round(last.y)} ${Math.round(last.width)}x${Math.round(last.height)}`;
  throw new Error(
    `visual surface for "${key}" did not settle within ${SETTLE_TIMEOUT_MS} ms (last rect: ${rect})`,
  );
}

/**
 * Images inside the surface only: wait for each `<img>` under the surface to be fetched AND
 * decoded, plus web fonts. Siblings are hidden at this point, so their images cannot affect the
 * capture.
 */
async function waitForAssets(page: Page, locator: Locator): Promise<void> {
  const handle = await locator.elementHandle({ timeout: 5_000 });
  if (handle === null) {
    throw new Error("the visual surface element disappeared before its assets were ready");
  }
  try {
    await page.waitForFunction(
      (target) => Array.from(target.querySelectorAll("img")).every((image) => image.complete),
      handle,
      { timeout: 20_000 },
    );
    await locator.evaluate(async (target) => {
      await Promise.all(
        Array.from(target.querySelectorAll("img"), (image) => image.decode().catch(() => undefined)),
      );
      await document.fonts.ready.then(() => undefined);
    });
  } finally {
    await handle.dispose();
  }
}

/**
 * Screenshot only the window element: hide every sibling along the ancestor chain (map tiles,
 * other windows, HUD chrome) with `visibility: hidden` so the clipped corners / translucent
 * edges see a stable neutral background instead of a whole page. Layout is unchanged.
 */
async function isolateSurface(locator: Locator): Promise<void> {
  await locator.evaluate((target) => {
    const KEEP = new Set(["STYLE", "SCRIPT", "LINK", "META", "TITLE", "HEAD"]);
    let node: Element | null = target;
    while (node !== null) {
      const parent: Element | null = node.parentElement;
      if (parent !== null) {
        const siblings: Element[] = Array.from(parent.children);
        for (const sibling of siblings) {
          if (sibling === node || KEEP.has(sibling.tagName)) continue;
          (sibling as HTMLElement).style.setProperty("visibility", "hidden", "important");
        }
      }
      node = parent;
    }
    document.documentElement.style.setProperty("background", "#000", "important");
    if (document.body !== null) {
      document.body.style.setProperty("background", "#000", "important");
    }
    // Freeze every CSS animation/transition and drop backdrop blurs permanently for this capture:
    // Playwright's cancel/resume churn and composited backdrop blur can change glyph rasterisation
    // between runs even on the same tree.
    const frozen = document.createElement("style");
    frozen.textContent =
      "*, *::before, *::after { animation: none !important; transition: none !important; backdrop-filter: none !important; -webkit-backdrop-filter: none !important; }";
    document.head.appendChild(frozen);
  });
}

/** Gallery sidecar (approve runs only): `gallery.mjs --dir e2e/visual/__baselines__` reads these. */
function writeGallerySidecar(key: string, slug: string, box: Box): void {
  fs.mkdirSync(BASELINES, { recursive: true });
  fs.writeFileSync(
    path.join(BASELINES, `${slug}.json`),
    `${JSON.stringify(
      {
        screen: key,
        label: key,
        width: Math.round(box.width),
        height: Math.round(box.height),
        png: `${slug}.png`,
      },
      null,
      2,
    )}\n`,
    "utf8",
  );
}

for (const snapshot of snapshots) {
  base(snapshot.key, async () => {
    const page = sharedPage;
    if (page === null) throw new Error("the shared visual page was not created");
    const errorsBefore = pageErrors.length;

    await openTable(page, snapshot.file);

    const locator = await waitForSurface(page, surfaceMarker(snapshot.key), snapshot.key);
    await isolateSurface(locator);
    await waitForAssets(page, locator);
    const box = await settleRect(page, locator, snapshot.key);

    const slug = slugFor(snapshot.key);
    const approving = base.info().config.updateSnapshots !== "none";
    if (approving) writeGallerySidecar(snapshot.key, slug, box);

    await expect(locator).toHaveScreenshot(`${slug}.png`, {
      maxDiffPixels: MAX_DIFF_PIXELS,
      animations: "disabled",
      mask: [
        page.getByTestId("chess-clock"),
        page.locator('[aria-label="Seconds left"]'),
      ],
    });

    // Only JavaScript errors (pageerror) and HTTP 5xx responses fail the test: missing graphics
    // are expected (art lives outside the repo) and console noise / 404s are ignored.
    const errors = pageErrors.slice(errorsBefore).filter((line) => /^pageerror:|^http 5\d\d/.test(line));
    expect(errors, `page errors while showing ${snapshot.key}`).toEqual([]);
  });
}
