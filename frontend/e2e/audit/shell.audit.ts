/*
 * T-0523 — the pre-game shell screenshot audit.
 *
 * The window sweep (`windows.audit.ts`) only photographs the in-game decision windows, so the
 * screens a player meets before the game — main menu, lobby browser, lobby room, faction
 * picker, codex — were never pictured. This file photographs each of them at 1920x1080,
 * 1366x768 and 1280x720 into `fuzz_reports/shell/shots/<screen>__<width>.png`, with a sidecar
 * JSON per shot:
 * horizontal page overflow (`scrollWidth > clientWidth`), text under 12px, clipped buttons
 * (the pure `evaluateClippedButtons` from `./windowChecks`, fed with shell-scoped facts) and,
 * for the faction picker, the `centred` verdict (`evaluateCentred`) against the free area
 * (viewport horizontally; from `max(--map-viewport-top, --banner-slot-h)` down). Console
 * errors come from the shared `watchErrors` collector (`../fixtures`).
 *
 * Findings never fail the run; a harness error (a screen never opened, no
 * inspection) DOES fail it, as does taking no screenshot at all
 * (`test.afterAll`). The audit config seeds its isolated servers (backend :8100 /
 * frontend :5273, temporary saves dir) — the user's `saves/` is never touched, and the lobby
 * this file opens on the isolated backend is closed again by the next screen that needs one
 * (`closeLeftoverLobby`).
 *
 * Run with `npm run e2e:shell`; the gallery over these shots is `gallery.mjs --dir
 * fuzz_reports/shell/shots`.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { test as base, expect, type BrowserContext, type Page } from "@playwright/test";
import { closeLeftoverLobby, watchErrors } from "../fixtures";
import {
  evaluateCentred,
  evaluateClippedButtons,
  parseViewportTopPx,
  type ButtonClipFact,
  type RectLike,
} from "./windowChecks";

const FRONTEND_PORT = Number(process.env.E2E_FRONTEND_PORT || 5273);
const BASE_URL = `http://localhost:${FRONTEND_PORT}`;

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, "../../..");
const SHOTS = path.join(REPO, "fuzz_reports", "shell", "shots");

const SIZES = [
  { width: 1920, height: 1080 },
  { width: 1366, height: 768 },
  { width: 1280, height: 720 },
] as const;

const MIN_FONT_PX = 12;

/* ---------------------------------------------------------------- page inspection -------------- */

type ShellCheck = { name: string; ok: boolean; detail?: string; dx?: number; dy?: number };

type ShellInspection = {
  viewport: { width: number; height: number };
  overflow: { scrollWidth: number; clientWidth: number; scrollHeight: number; clientHeight: number };
  /** Visible text under the minimum size, already formatted (`"11px: \"…\""`). */
  tinyText: string[];
  /** Every enabled button/link on the screen with its visible (scroll-clipped) box. */
  buttons: ButtonClipFact[];
  /** Rect of the faction-picker dialog, or `null` when this screen has none. */
  pickerPanel: RectLike | null;
  /** Computed `top` probes (raw CSS, parsed in Node), as in `windows.audit.ts`. */
  viewportTopCss: string | null;
  bannerSlotCss: string | null;
};

type InspectArg = { minFontPx: number; pickerText: string | null };

/**
 * Runs in the browser. Collects plain facts only (see `windowChecks.ts`): page overflow,
 * tiny text, per-button clip facts against the box the clipping ancestors (and the page
 * itself, which scrolls) leave visible, the picker dialog rect, and the two top probes.
 */
function inspectShell(arg: InspectArg): ShellInspection {
  const EPS = 1.5;

  type CheckedElement = Element & { checkVisibility?: (options?: object) => boolean };

  const visible = (el: Element): boolean => {
    const rect = el.getBoundingClientRect();
    if (rect.width < 1 || rect.height < 1) return false;
    const style = getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") {
      return false;
    }
    const check = (el as CheckedElement).checkVisibility;
    if (typeof check === "function") {
      try {
        if (
          !check.call(el, {
            opacityProperty: true,
            visibilityProperty: true,
            contentVisibilityAuto: true,
          })
        ) {
          return false;
        }
      } catch {
        /* older Chromium: the computed-style test above already decided */
      }
    }
    return true;
  };

  const text = (el: Element | null): string =>
    (el?.textContent ?? "").replace(/\s+/g, " ").trim();

  const disabled = (el: Element): boolean =>
    el.hasAttribute("disabled") ||
    el.getAttribute("aria-disabled") === "true" ||
    (el as HTMLButtonElement).disabled === true;

  const rectOf = (el: Element) => {
    const r = el.getBoundingClientRect();
    return { x: r.left, y: r.top, width: r.width, height: r.height };
  };

  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const rootEl = document.documentElement;

  /* Tiny text: the same own-text rule as the window sweep. */
  const tinyText: string[] = [];
  for (const el of Array.from(document.querySelectorAll("*"))) {
    if (!(el instanceof HTMLElement) && !(el instanceof SVGElement)) continue;
    if (!visible(el)) continue;
    const style = getComputedStyle(el);
    if (style.display === "inline") continue;
    const hasOwnText = Array.from(el.childNodes).some(
      (node) => node.nodeType === Node.TEXT_NODE && (node.textContent ?? "").trim().length > 0,
    );
    if (!hasOwnText) continue;
    const size = Number.parseFloat(style.fontSize);
    if (Number.isFinite(size) && size > 0 && size < arg.minFontPx) {
      tinyText.push(`${size}px: "${text(el).slice(0, 32)}"`);
    }
  }

  /* Button clip facts, shell-scoped: the clip box is the viewport intersected with every
     clipping ancestor up to the root; an axis is revealable when the page itself scrolls
     there or a clipping ancestor scrolls there with capacity. Judged in Node. */
  const intersectRects = (a: RectLike, b: RectLike): RectLike => {
    const x = Math.max(a.x, b.x);
    const y = Math.max(a.y, b.y);
    return {
      x,
      y,
      width: Math.max(0, Math.min(a.x + a.width, b.x + b.width) - x),
      height: Math.max(0, Math.min(a.y + a.height, b.y + b.height) - y),
    };
  };
  const scrollingElement = document.scrollingElement;
  const pageRevealX = scrollingElement ? scrollingElement.scrollWidth > scrollingElement.clientWidth + EPS : false;
  const pageRevealY = scrollingElement ? scrollingElement.scrollHeight > scrollingElement.clientHeight + EPS : false;
  const buttons: ButtonClipFact[] = Array.from(
    document.querySelectorAll("button, [role='button'], a[href], input[type='button'], input[type='submit']"),
  )
    .filter((el) => visible(el) && !disabled(el))
    .map((el) => {
      const buttonRect = rectOf(el);
      let clipRect: RectLike = { x: 0, y: 0, width: vw, height: vh };
      let revealableX = pageRevealX;
      let revealableY = pageRevealY;
      let ancestor: Element | null = el.parentElement;
      while (ancestor !== null) {
        const style = getComputedStyle(ancestor);
        if (style.overflowX !== "visible" || style.overflowY !== "visible") {
          clipRect = intersectRects(clipRect, rectOf(ancestor));
          const anc = ancestor as HTMLElement;
          if (
            (style.overflowX === "auto" || style.overflowX === "scroll") &&
            anc.scrollWidth > anc.clientWidth + EPS
          ) {
            revealableX = true;
          }
          if (
            (style.overflowY === "auto" || style.overflowY === "scroll") &&
            anc.scrollHeight > anc.clientHeight + EPS
          ) {
            revealableY = true;
          }
        }
        ancestor = ancestor.parentElement;
      }
      return {
        label: (el.getAttribute("aria-label") ?? text(el)).trim().slice(0, 60),
        buttonRect,
        clipRect,
        revealableX,
        revealableY,
      };
    });

  /* The faction-picker dialog (only asked for on that screen): the visible dialog whose
     accessible name or visible title carries the picker text. */
  let pickerPanel: RectLike | null = null;
  if (arg.pickerText !== null) {
    const dialog = Array.from(document.querySelectorAll("[role='dialog']")).find(
      (el) =>
        visible(el) &&
        ((el.getAttribute("aria-label") ?? "").includes(arg.pickerText!) ||
          text(el).includes(arg.pickerText!)),
    );
    if (dialog) pickerPanel = rectOf(dialog);
  }

  const probeTop = (cssVar: string): string | null => {
    const probeEl = document.createElement("div");
    probeEl.style.cssText = `position:absolute;visibility:hidden;top:${cssVar}`;
    document.documentElement.appendChild(probeEl);
    const resolved = getComputedStyle(probeEl).top;
    probeEl.remove();
    return resolved;
  };

  return {
    viewport: { width: vw, height: vh },
    overflow: {
      scrollWidth: Math.max(rootEl.scrollWidth, document.body?.scrollWidth ?? 0),
      clientWidth: rootEl.clientWidth,
      scrollHeight: Math.max(rootEl.scrollHeight, document.body?.scrollHeight ?? 0),
      clientHeight: rootEl.clientHeight,
    },
    tinyText,
    buttons,
    pickerPanel,
    viewportTopCss: probeTop("var(--map-viewport-top)"),
    bannerSlotCss: probeTop("var(--banner-slot-h, 0px)"),
  };
}

/** The T-0523 free area around a centred panel (see the file header). `null` = unresolved top. */
function centredFreeRect(inspection: ShellInspection): RectLike | null {
  const viewportTopPx = parseViewportTopPx(inspection.viewportTopCss);
  if (viewportTopPx === null) return null;
  const bannerSlotPx = parseViewportTopPx(inspection.bannerSlotCss) ?? 0;
  const top = Math.max(viewportTopPx, bannerSlotPx);
  return {
    x: 0,
    y: top,
    width: inspection.viewport.width,
    height: Math.max(0, inspection.viewport.height - top),
  };
}

function shellChecks(inspection: ShellInspection, picker: boolean): ShellCheck[] {
  const checks: ShellCheck[] = [];
  const { overflow } = inspection;
  const overflowOk = overflow.scrollWidth <= overflow.clientWidth;
  checks.push({
    name: "no-horizontal-overflow",
    ok: overflowOk,
    detail: overflowOk
      ? `scrollWidth ${overflow.scrollWidth} <= clientWidth ${overflow.clientWidth}`
      : `scrollWidth ${overflow.scrollWidth} > clientWidth ${overflow.clientWidth} (page is ${overflow.scrollHeight}px tall in a ${overflow.clientHeight}px viewport)`,
  });
  checks.push({
    name: "no-tiny-font",
    ok: inspection.tinyText.length === 0,
    detail:
      inspection.tinyText.length === 0
        ? `every text >= ${MIN_FONT_PX}px`
        : inspection.tinyText.slice(0, 5).join("; "),
  });
  const clipped = evaluateClippedButtons(inspection.buttons);
  checks.push({ name: "no-clipped-button", ok: clipped.ok, detail: clipped.detail });
  if (picker) {
    if (inspection.pickerPanel === null) {
      checks.push({ name: "centred", ok: false, detail: "faction picker dialog not found" });
    } else {
      const free = centredFreeRect(inspection);
      if (free === null) {
        checks.push({
          name: "centred",
          ok: false,
          detail: "could not resolve --map-viewport-top for the free area",
        });
      } else {
        const verdict = evaluateCentred(inspection.pickerPanel, free);
        checks.push({
          name: "centred",
          ok: verdict.ok,
          detail: `faction picker: dx ${Math.round(verdict.dx)}px dy ${Math.round(verdict.dy)}px (panel ${Math.round(inspection.pickerPanel.width)}x${Math.round(inspection.pickerPanel.height)} vs free area ${Math.round(free.width)}x${Math.round(free.height)} from y ${Math.round(free.y)}px)`,
          dx: Math.round(verdict.dx),
          dy: Math.round(verdict.dy),
        });
      }
    }
  }
  return checks;
}

/* ---------------------------------------------------------------- navigation ------------------- */

/** Waits until fonts and images have loaded and no finite animation is still running. */
async function settleShellPage(page: Page): Promise<void> {
  await page.waitForLoadState("networkidle", { timeout: 15_000 }).catch(() => undefined);
  await page
    .evaluate(async () => {
      await document.fonts.ready.catch(() => undefined);
      const pending = Array.from(document.images).filter((img) => !img.complete);
      if (pending.length > 0) {
        await Promise.race([
          Promise.all(
            pending.map(
              (img) =>
                new Promise<void>((resolve) => {
                  img.addEventListener("load", () => resolve(), { once: true });
                  img.addEventListener("error", () => resolve(), { once: true });
                }),
            ),
          ),
          new Promise((resolve) => setTimeout(resolve, 5_000)),
        ]);
      }
    })
    .catch(() => undefined);
  // Ambient infinite animations (radar sweep, star drift) never finish; only finite ones
  // mean the screen is still moving.
  await page
    .waitForFunction(
      () =>
        document.getAnimations().every((animation) => {
          if (animation.playState !== "running") return true;
          const timing = animation.effect?.getTiming();
          return (
            timing?.iterations === Infinity ||
            (timing !== undefined &&
              timing.duration !== null &&
              timing.duration !== Infinity &&
              animation.currentTime !== null &&
              animation.currentTime >= timing.duration)
          );
        }),
      null,
      { timeout: 10_000 },
    )
    .catch(() => undefined);
  await page.waitForTimeout(300);
}

async function gotoMenu(page: Page): Promise<void> {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Play", exact: true })).toBeVisible();
}

async function openLobbyBrowser(page: Page): Promise<void> {
  await gotoMenu(page);
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByRole("textbox", { name: "Your name" })).toBeVisible();
}

/** The lobby creator (T-0533): reached from Play before any lobby exists. */
async function openLobbyCreator(page: Page): Promise<void> {
  await closeLeftoverLobby(page);
  await openLobbyBrowser(page);
  await page.getByRole("textbox", { name: "Your name" }).fill("Auditor");
  await page.getByRole("button", { name: "Create lobby" }).click();
  await expect(page.getByRole("heading", { name: "Create lobby" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Open lobby" })).toBeVisible();
}

/** The lobby room with 4 seats, the last two taken by bots (host + 2 bots + 1 open seat). */
async function openLobbyRoomFourSeats(page: Page): Promise<void> {
  await closeLeftoverLobby(page);
  await openLobbyBrowser(page);
  await page.getByRole("textbox", { name: "Your name" }).fill("Auditor");
  await page.getByRole("button", { name: "Create lobby" }).click();
  // T-0533: the name and player count live in the creator, before "Open lobby".
  await page.getByRole("textbox", { name: "Lobby name" }).fill("Shell audit");
  await page
    .getByRole("radiogroup", { name: "Number of players" })
    .getByRole("radio", { name: "4", exact: true })
    .click();
  await page.getByRole("button", { name: "Open lobby" }).click();
  // Draft table landmarks (T-0527): seat list left, Factions board centre —
  // the old `main` "Players around the table" landmark is gone.
  await expect(page.getByRole("complementary", { name: "Seats" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Draft board" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Choosing for: seat 1" })).toBeVisible();
  await expect(page.getByRole("article", { name: "Seat 4" })).toBeVisible();
  await page.getByRole("button", { name: "Add a bot as seat 3" }).click();
  await page.getByRole("button", { name: "Add a bot as seat 4" }).click();
  await expect
    .poll(async () => page.getByText("Bot", { exact: true }).count(), { timeout: 20_000 })
    .toBeGreaterThanOrEqual(2);
}

/** The creator switched to Milty (T-0537 shots): Milty block + Generate draft. */
async function openMiltyCreator(page: Page): Promise<void> {
  // A leftover lobby draft (Random, from an earlier screen) makes the
  // stateless preview generate refuse ("not a Milty lobby"); an open-reset
  // plus close clears it (same trick as e2e/milty-draft.e2e.ts).
  const reopened = await page.request.post("/bot/lobby/open", { data: { reset: true } });
  expect(reopened.ok()).toBe(true);
  await closeLeftoverLobby(page);
  await openLobbyCreator(page);
  await page.getByRole("textbox", { name: "Lobby name" }).fill("Shell audit milty");
  await page.getByRole("radio", { name: "Milty", exact: true }).click();
  await expect(page.getByRole("region", { name: "Milty draft settings" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Generate draft" })).toBeVisible();
}

/** The slice-settings window over the Milty creator (T-0537 shot). */
async function openSliceSettings(page: Page): Promise<void> {
  await openMiltyCreator(page);
  await page.getByRole("button", { name: "Milty slice settings" }).click();
  await expect(page.getByRole("dialog", { name: "Milty slice settings" })).toBeVisible();
}

/** The host Milty preview after "Generate draft" (T-0537 shot). */
async function openMiltyPreview(page: Page): Promise<void> {
  await openMiltyCreator(page);
  await page.getByRole("button", { name: "Generate draft" }).click();
  await expect(page.getByRole("heading", { name: "Milty draft preview" })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByRole("article", { name: "Slice A" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Accept and open lobby" })).toBeVisible();
  // The click on "Generate draft" may have scrolled the setup screen; the
  // shot should start at the preview title.
  await page.getByRole("heading", { name: "Milty draft preview" }).evaluate((el) => {
    let node: HTMLElement | null = el;
    while (node !== null) {
      if (node.scrollHeight > node.clientHeight) {
        node.scrollTop = 0;
        return;
      }
      node = node.parentElement;
    }
  });
}

/** The Milty lobby before the draft starts: order strip waiting, Slices tab. */
async function openMiltyLobby(page: Page): Promise<void> {
  await openMiltyPreview(page);
  await page.getByRole("button", { name: "Accept and open lobby" }).click();
  await expect(page.getByRole("region", { name: "Draft board" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("tab", { name: "Slices" })).toBeVisible();
  await page.getByRole("tab", { name: "Slices" }).click();
  await expect(page.getByRole("button", { name: "Start draft" })).toBeVisible();
  await expect(page.getByRole("article", { name: "Slice A" })).toBeVisible();
}

/** The Milty lobby mid-draft: all seats filled, draft started, one slice taken. */
async function openMiltyLobbyDraft(page: Page): Promise<void> {
  await openMiltyLobby(page);
  // Click, then keep confirming against the server (a poll-applied draft
  // can land between the click and the debounced patch; retry the click).
  const serverSlotControl = async (seatIndex: number): Promise<string | null> => {
    const res = await page.request.get("/bot/lobby");
    const body = (await res.json()) as { draft?: { slots?: Array<{ controlType?: string }> } };
    return body.draft?.slots?.[seatIndex]?.controlType ?? null;
  };
  for (let seat = 2; seat <= 6; seat++) {
    await expect
      .poll(
        async () => {
          if ((await serverSlotControl(seat - 1)) === "BOT") return true;
          const addBot = page.getByRole("button", { name: `Add a bot as seat ${seat}` });
          if ((await addBot.count()) > 0 && (await addBot.isEnabled())) {
            await addBot.click().catch(() => undefined);
          }
          return false;
        },
        { timeout: 30_000, message: `seat ${seat} is a bot on the server` },
      )
      .toBe(true);
  }
  await expect(page.getByRole("button", { name: "Start draft" })).toBeEnabled();
  await page.getByRole("button", { name: "Start draft" }).click();
  const takeSlice = page.locator('button[aria-label^="Take slice"]:not([disabled])').first();
  await expect(takeSlice).toBeVisible({ timeout: 30_000 });
  await takeSlice.click();
  await expect(page.getByText(/Taken by seat/, { exact: false }).first()).toBeVisible();
}

/** T-0609: the Milty lobby mid-draft on the Factions and Positions tabs (PG-40). */
async function openMiltyLobbyFactions(page: Page): Promise<void> {
  await openMiltyLobbyDraft(page);
  await page.getByRole("tab", { name: "Factions" }).click();
  await expect(page.getByRole("tab", { name: "Factions" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await expect(page.getByRole("group", { name: "Factions" })).toBeVisible();
}

async function openMiltyLobbyPositions(page: Page): Promise<void> {
  await openMiltyLobbyDraft(page);
  await page.getByRole("tab", { name: "Positions" }).click();
  await expect(page.getByRole("tab", { name: "Positions" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await expect(page.getByRole("group", { name: "Positions" })).toBeVisible();
}

/** T-0605: main menu subpages and modals reachable before a game starts. */
async function openRules(page: Page): Promise<void> {
  await gotoMenu(page);
  await page.getByRole("button", { name: "Rules", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Rules", exact: true })).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Search topics" })).toBeVisible();
}

async function openLibrary(page: Page): Promise<void> {
  await gotoMenu(page);
  await page.getByRole("button", { name: "Components", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Components library" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Component categories" })).toBeVisible();
}

async function openRound(page: Page): Promise<void> {
  await page.goto("/round");
  await expect(page.getByRole("heading", { name: "How a round works" })).toBeVisible();
}

async function openNews(page: Page): Promise<void> {
  await gotoMenu(page);
  await page.getByRole("button", { name: "What's new", exact: true }).click();
  await expect(page.getByRole("heading", { name: "What's new", exact: true })).toBeVisible();
}

async function openSettings(page: Page): Promise<void> {
  await gotoMenu(page);
  await page.getByRole("button", { name: "Settings", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Settings" })).toBeVisible();
}

async function openHowToPlay(page: Page): Promise<void> {
  await gotoMenu(page);
  await page.getByRole("button", { name: "How to play", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "How to play" })).toBeVisible();
}

async function openLoadGame(page: Page): Promise<void> {
  await gotoMenu(page);
  await page.getByRole("button", { name: "Load game", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Load game" })).toBeVisible();
}

async function openMenuPax(page: Page): Promise<void> {
  await gotoMenu(page);
  const paxSwitch = page.getByRole("switch", { name: "PAX" });
  await expect(paxSwitch).toBeVisible();
  if (!(await paxSwitch.isChecked())) await paxSwitch.click();
  await expect(paxSwitch).toBeChecked();
  await paxSwitch.evaluate((el) => el.scrollIntoView({ block: "center", behavior: "instant" }));
}

async function openFactionPreview(page: Page): Promise<void> {
  // Draft table (T-0527): adding the bots selected seats 3/4 as active, so
  // re-select seat 1 via its plate before opening the preview from the board.
  await page.getByRole("button", { name: /Faction for seat 1: Random/ }).click();
  await expect(page.getByRole("heading", { name: "Choosing for: seat 1" })).toBeVisible();
  await page.getByRole("button", { name: "The Federation of Sol", exact: true }).click();
  await expect(page.getByRole("dialog", { name: /Faction for seat 1/ })).toBeVisible();
}

type Screen = {
  id: string;
  /** Shot file stem when it must stay stable across an id rename. */
  shot?: string;
  label: string;
  picker: boolean;
  open: (page: Page) => Promise<void>;
};

const SCREENS: Screen[] = [
  { id: "menu", label: "Main menu", picker: false, open: gotoMenu },
  { id: "lobby-browser", label: "Lobby browser (Play)", picker: false, open: openLobbyBrowser },
  { id: "lobby-creator", label: "Lobby creator", picker: false, open: openLobbyCreator },
  {
    id: "lobby-room",
    label: "Lobby room (4 seats, 2 bots)",
    picker: false,
    open: openLobbyRoomFourSeats,
  },
  {
    // Renamed from "faction-picker" in T-0527 attempt 2 (the picker modal is
    // gone); `shot` keeps the screenshot file names stable.
    id: "faction-preview",
    shot: "faction-picker",
    label: "Faction preview (seat 1)",
    picker: true,
    open: async (page) => {
      await openLobbyRoomFourSeats(page);
      await openFactionPreview(page);
    },
  },
  // T-0537: the Milty creator family. `lobby-creator` above is the Random
  // creator shot; these add Milty creator, slice settings, host preview and
  // the Milty lobby before start and mid-draft.
  { id: "creator-milty", label: "Lobby creator (Milty)", picker: false, open: openMiltyCreator },
  { id: "slice-settings", label: "Milty slice settings window", picker: false, open: openSliceSettings },
  { id: "milty-preview", label: "Host Milty preview", picker: false, open: openMiltyPreview },
  { id: "milty-lobby", label: "Milty lobby (before start)", picker: false, open: openMiltyLobby },
  {
    id: "milty-lobby-draft",
    label: "Milty lobby (mid-draft)",
    picker: false,
    open: openMiltyLobbyDraft,
  },
  {
    id: "milty-lobby-factions",
    label: "Milty lobby (mid-draft, Factions tab)",
    picker: false,
    open: openMiltyLobbyFactions,
  },
  {
    id: "milty-lobby-positions",
    label: "Milty lobby (mid-draft, Positions tab)",
    picker: false,
    open: openMiltyLobbyPositions,
  },
  {
    id: "codex",
    label: "Faction Codex gallery",
    picker: false,
    open: async (page) => {
      await page.goto("/codex");
      await expect(page.getByRole("textbox", { name: "Search factions" })).toBeVisible();
    },
  },
  {
    id: "codex-sol",
    label: "Faction Codex — Sol",
    picker: false,
    open: async (page) => {
      await page.goto("/codex/sol");
      await expect(page.getByRole("link", { name: /All factions/ })).toBeVisible();
    },
  },
  // T-0605: pre-game pages and modals reachable from the main menu.
  { id: "rules", label: "Rules browser", picker: false, open: openRules },
  { id: "library", label: "Components library", picker: false, open: openLibrary },
  { id: "round", label: "How a round works", picker: false, open: openRound },
  { id: "news", label: "What's new page", picker: false, open: openNews },
  { id: "settings", label: "Settings modal", picker: false, open: openSettings },
  { id: "how-to-play", label: "How to play modal", picker: false, open: openHowToPlay },
  { id: "load-game", label: "Load game modal", picker: false, open: openLoadGame },
  { id: "menu-pax", label: "Main menu (PAX on)", picker: false, open: openMenuPax },
];

/* ---------------------------------------------------------------- the run ---------------------- */

const counters = { screenshots: 0, failedChecks: 0 };

function writeJson(file: string, value: unknown): void {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, `${JSON.stringify(value, null, 2)}\n`, "utf8");
}

base.describe.configure({ mode: "serial" });

/* One browser context for the whole file (one worker, serial), as in `windows.audit.ts`: a
   fresh context per test would make the dev server ship the app's modules again per screen. */
let sharedContext: BrowserContext | null = null;
let sharedPage: Page | null = null;
let pageErrors: string[] = [];
/** Non-OK HTTP responses (a browser "Failed to load resource" console line names no URL). */
const failedRequests: { status: number; url: string }[] = [];

base.beforeAll(async ({ browser }) => {
  sharedContext = await browser.newContext({
    baseURL: BASE_URL,
    viewport: SIZES[0],
    reducedMotion: "reduce",
  });
  await sharedContext.addInitScript(() => {
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem("ti4_settings", JSON.stringify({ ...current, adminFastMode: true }));
    localStorage.setItem("tutorial:tips-off", "1");
  });
  sharedPage = await sharedContext.newPage();
  pageErrors = watchErrors(sharedPage);
  sharedPage.on("response", (response) => {
    if (response.status() >= 400) {
      failedRequests.push({ status: response.status(), url: response.url() });
    }
  });
  // Warm the dev server's module graph once, outside the timed tests.
  await sharedPage.goto("/");
});

base.afterAll(async () => {
  await sharedContext?.close();
  sharedContext = null;
  sharedPage = null;
  // The tooling proof: the harness must have produced at least one real screenshot.
  expect(counters.screenshots, "screenshots were written").toBeGreaterThan(0);
});

for (const screen of SCREENS) {
  base(`[shell] ${screen.id}`, async () => {
    base.setTimeout(300_000);
    const page = sharedPage;
    if (page === null) throw new Error("the shared shell audit page was not created");
    const errors = pageErrors;
    const harnessErrors: string[] = [];

    for (const size of SIZES) {
      const shotId = screen.shot ?? screen.id;
      const png = path.join(SHOTS, `${shotId}__${size.width}.png`);
      const json = path.join(SHOTS, `${shotId}__${size.width}.json`);
      const errorsBefore = errors.length;
      const requestsBefore = failedRequests.length;
      let harnessError: string | null = null;
      let inspection: ShellInspection | null = null;
      try {
        await page.setViewportSize({ width: size.width, height: size.height });
        await screen.open(page);
        await settleShellPage(page);
        inspection = await page.evaluate(inspectShell, {
          minFontPx: MIN_FONT_PX,
          pickerText: screen.picker ? "Faction for seat 1" : null,
        });
      } catch (error) {
        harnessError = (error as Error).message;
        errors.push(`harness: ${harnessError}`);
      }
      try {
        fs.mkdirSync(path.dirname(png), { recursive: true });
        await page.screenshot({ path: png });
        counters.screenshots += 1;
      } catch (error) {
        harnessError ??= (error as Error).message;
        errors.push(`harness: ${(error as Error).message}`);
      }
      const checks: ShellCheck[] =
        inspection !== null
          ? shellChecks(inspection, screen.picker)
          : [{ name: "harness", ok: false, detail: harnessError ?? "no inspection" }];
      if (harnessError !== null && inspection !== null) {
        checks.push({ name: "harness", ok: false, detail: harnessError });
      }
      writeJson(json, {
        screen: screen.id,
        label: screen.label,
        width: size.width,
        height: size.height,
        png: path.relative(REPO, png).replace(/\\/g, "/"),
        harness_error: harnessError,
        checks,
        inspection,
        console_errors: errors.slice(errorsBefore),
        failed_requests: failedRequests.slice(requestsBefore),
      });
      counters.failedChecks += checks.filter((check) => !check.ok).length;
      if (harnessError !== null) {
        harnessErrors.push(`${screen.id} ${size.width}: ${harnessError}`);
      }
      if (process.env.AUDIT_DEBUG) {
        console.log(
          `[shell] ${screen.id} ${size.width}: ${inspection ? `${inspection.buttons.length} button(s)` : "no inspection"}${harnessError ? `, harness: ${harnessError.slice(0, 120)}` : ""}`,
        );
      }
    }
    // A screen that never opened is a harness failure, not a finding: fail
    // loudly (after every shot/sidecar is written) instead of passing green
    // over the wrong screen's picture. Findings above stay non-failing.
    expect(harnessErrors, "harness errors (screen never opened)").toEqual([]);
  });
}
