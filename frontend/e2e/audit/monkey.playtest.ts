/*
 * T-0736 — the UI monkey: one browser seat of a live game against bots.
 *
 * For each selected game (`MONKEY_GAMES`, default `official-4p,pax-4p`; seat 1 is HUMAN, the
 * other seats are BOT and the backend runs `--bots --bot greedy:explore=0.3`) the spec creates
 * the game through the API, opens `/game` and plays the human seat by clicking only controls the
 * UI offers. Every poll reads web-data from this seat's perspective (`viewing_player=<seat>`)
 * and asks whether the game waits for it (`waitReasons` blocking reasons, an open window for this
 * responder, or an offer for this seat). When the seat must act, an enabled control must become
 * visible within `MONKEY_ACT_MS` (default 15 s) - role-based buttons of the decision surfaces, a
 * draggable legal card, or a map target the UI highlights - and one is picked uniformly with a
 * seeded RNG (`MONKEY_SEED`) and clicked. Two watchdog clocks: (a) must act but no enabled control
 * visible for `MONKEY_ACT_MS`, and (b) must act, controls visible, but no real progress
 * (`current_seq` advance or must-act state change) for `MONKEY_STALL_MS` (default 120 s). After
 * `PROGRESS_BIAS_AFTER` non-progress clicks the pick prefers commit-set controls
 * (`PROGRESS_CONTROL_NAMES`), so (b) only fires after the seat's progress controls were tried
 * (or none were visible). A missing control, stalled progress, a page error, a console error, a
 * 5xx response or a stall (180 s without progress while idle) fails the test after writing a
 * finding into `fuzz_reports/monkey/<game>/`: `failure.png`, `failure.json` (seat, web-data
 * excerpt, visible controls, recent actions, failed requests) and `failure.db` (the current
 * game's save, copied out of the saves dir by its name from `GET /bot/saves`). Every run ends
 * with `summary.json` (outcome, duration, decisions).
 *
 * Never clicked: the deny list in `DENY_CONTROL_NAMES` (undo, God-Mode, leave/new game, save
 * delete, settings, bug report, browser navigation). Pure window chrome (close/minimize/expand,
 * expand/collapse hand, expand/collapse strategy) is not counted as a decision control.
 *
 * Budget is `MONKEY_MINUTES` (default 30) per game; reaching it without a failure is a normal
 * end ("time-budget"), not an error. The `.playtest.ts` suffix keeps the spec out of the
 * default and audit e2e globs; only `playwright.playtest.config.ts` collects it.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import type { Page } from "@playwright/test";
import { expect, test, MONKEY_REPORT_DIR, MONKEY_SAVES_DIR } from "../fixtures";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, "../../..");
const OUT_ROOT = path.join(REPO, MONKEY_REPORT_DIR);
const SAVES_DIR = path.join(REPO, MONKEY_SAVES_DIR);

const POLL_MS = 400;
const CLICK_SETTLE_MS = 350;
const STALL_MS = 180_000;
const PROGRESS_BIAS_AFTER = 5;
const WEB_DATA_MAX_AGE_MS = 1_500;
const VIEWPORT = { width: 1920, height: 1080 } as const;

/**
 * Commit-set controls: accessible names from the real UI whose click is expected to advance the
 * game. After `PROGRESS_BIAS_AFTER` non-progress clicks the monkey prefers these, so the
 * progress watchdog (b) only fires after the seat's commit controls were tried (or none were
 * visible). Sources: TurnControls (`End turn`, `Pass`, `Next player`), StrategyPick
 * (`Confirm choice`), GameSetupOverlay (`Ready`, `Begin the Strategy Phase`), tactical panel
 * primary actions (`Next step`, `End action without moving`, `Continue without moving`, `Finish action`, `Start space
 * combat`, `Return to battle`), DecisionFrame/OffersModal (`Use`, `Use and pay`,
 * `Accept deal`, `Confirm`, `Don't use`, `Decline`, `Skip`) and modal confirm labels
 * (`Done`, `Continue`, `Finish`).
 */
const PROGRESS_CONTROL_NAMES: readonly RegExp[] = [
  /^End turn$/i,
  /^Pass$/i,
  /^Next player$/i,
  /^Next step$/i,
  /^(End action|Continue) without moving$/i,
  /^Finish action$/i,
  /^Start space combat$/i,
  /^Return to battle$/i,
  /^Ready$/i,
  /^Begin the Strategy Phase$/i,
  /^Use$/i,
  /^Use and pay$/i,
  /^Accept deal$/i,
  /^Confirm\b/i,
  /^Done$/i,
  /^Continue$/i,
  /^Finish$/i,
  /^Don't use$/i,
  /^Decline$/i,
  /^Skip$/i,
];

function isProgressControl(name: string): boolean {
  const trimmed = name.trim();
  return PROGRESS_CONTROL_NAMES.some((pattern) => pattern.test(trimmed));
}

/** The one deny list: controls the monkey never clicks (matched against accessible names). */
const DENY_CONTROL_NAMES = new RegExp(
  [
    "\\bundo\\b",
    "\\bredo\\b",
    "\\bgod[\\s-]?mode\\b",
    "\\bleave\\b",
    "\\bnew game\\b",
    "\\bsave\\b",
    "\\bdelete\\b",
    "\\bsettings\\b",
    "\\bbug report\\b",
    "\\breport bug\\b",
    "\\bbrowser navigation\\b",
    "\\bnavigate\\b",
  ].join("|"),
  "i",
);

/** Window chrome: visible, but not a decision control (so hiding a decision control fails). */
const CHROME_CONTROL_NAMES = new RegExp(
  [
    "^close$",
    "^minimi[sz]e\\b",
    "^collapse\\b",
    "^expand\\b",
    "^dismiss$",
    "^(show|hide) details\\b",
    "^hide\\s*:",
    "^filter$",
    "^show decisions\\b",
    "^optional\\b",
    "^more$",
    "^less$",
    "^open$",
    "^close tour$",
    "^drag\\b",
    "^map$",
  ].join("|"),
  "i",
);

type GameSpec = { id: string; players: number; pax: boolean; seed: number };

const GAMES: GameSpec[] = [
  { id: "official-4p", players: 4, pax: false, seed: 360_401 },
  { id: "pax-4p", players: 4, pax: true, seed: 360_402 },
];

function selectedGames(): GameSpec[] {
  const raw = process.env.MONKEY_GAMES?.trim();
  if (!raw) return GAMES;
  const wanted = raw.split(",").map((token) => token.trim()).filter(Boolean);
  const unknown = wanted.filter((id) => !GAMES.some((game) => game.id === id));
  if (unknown.length > 0) {
    throw new Error(
      `MONKEY_GAMES: unknown game(s) ${unknown.join(", ")} (known: ${GAMES.map((g) => g.id).join(", ")})`,
    );
  }
  return GAMES.filter((game) => wanted.includes(game.id));
}

function positiveNumber(name: string, fallback: number): number {
  const raw = process.env[name]?.trim();
  if (!raw) return fallback;
  const value = Number.parseFloat(raw);
  if (!Number.isFinite(value) || value <= 0) {
    throw new Error(`${name} must be a positive number, got ${JSON.stringify(raw)}`);
  }
  return value;
}

function monkeySeed(): number {
  const raw = process.env.MONKEY_SEED?.trim();
  if (!raw) return 736;
  const value = Number.parseInt(raw, 10);
  if (!Number.isFinite(value)) {
    throw new Error(`MONKEY_SEED must be an integer, got ${JSON.stringify(raw)}`);
  }
  return value >>> 0;
}

/** Small deterministic PRNG (mulberry32) so the same seed picks the same controls. */
function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/* ------------------------------------------------------------------ web-data ------------- */

type WaitReasonDto = {
  playerId: string;
  reasonCode: string;
  summary: string;
  blocking: boolean;
};

type OfferDto = { id: string; playerId: string; mandatory: boolean; label: string };

type PendingWindowDto = {
  windowType: string;
  currentResponder?: string | null;
  currentResponderId?: string | null;
  isComplete?: boolean;
};

type HeldPlayDto = {
  key?: string;
  playerId: string;
  cardId: string;
  eligible: string[];
  passed: string[];
};

type ReactionPauseDto = {
  key: string;
  label: string;
  eligible: string[];
  passed: string[];
};

type SetupDto = {
  stage: string;
  chooserId?: string | null;
  pending?: string[];
  ready?: string[];
  candidates?: string[];
  home?: { ready?: boolean; techAmount?: number; techChosen?: string[] } | null;
};

type PlayerDto = {
  discordId: string;
  faction: string;
  color: string;
  displayName?: string;
  playerName?: string;
  controlType?: string;
  passed?: boolean;
  active?: boolean;
  totalVps?: number;
};

type GameStateDto = {
  phase: string;
  activePlayer?: string | null;
  activeTurnPlayer?: string | null;
  speaker?: string | null;
  winner?: string | null;
  setup?: SetupDto | null;
  pendingWindow?: PendingWindowDto | null;
  pendingOffers?: OfferDto[];
  heldPlay?: HeldPlayDto | null;
  reactionPause?: ReactionPauseDto | null;
  pendingStrategy?: { initiative: number; ownerId: string; step: string } | null;
  activeCombat?: unknown;
  activeInvasion?: unknown;
  activeExploration?: unknown;
  productionGrant?: unknown;
  strategyPickCount?: number | null;
};

type MonkeyDoc = {
  gameState?: GameStateDto;
  waitReasons?: WaitReasonDto[];
  playerData?: PlayerDto[];
  vpsToWin?: number;
  gameRound?: number;
};

async function fetchWebData(page: Page, seatId: string): Promise<MonkeyDoc | null> {
  const response = await page.request.get(
    `/bot/api/public/game/local/web-data?viewing_player=${encodeURIComponent(seatId)}`,
  );
  if (!response.ok()) return null;
  return (await response.json()) as MonkeyDoc;
}

async function fetchSeq(page: Page): Promise<number | null> {
  const response = await page.request.get("/bot/history/activity");
  if (!response.ok()) return null;
  const body = (await response.json()) as { current_seq?: number | null };
  return body.current_seq ?? null;
}

type HumanSeat = { id: string; displayName: string };

/** The seat the browser plays: the single non-BOT player, with its faction's display name. */
async function fetchHumanSeat(page: Page): Promise<HumanSeat> {
  const response = await page.request.get("/bot/state");
  expect(response.ok(), `GET /bot/state: ${await response.text()}`).toBe(true);
  const body = (await response.json()) as {
    state: { players: Record<string, { control_type?: string; faction?: string | null }> };
  };
  const human = Object.entries(body.state.players).find(
    ([, player]) => player.control_type !== "BOT",
  );
  expect(human, "the table seats exactly one human in the browser").toBeDefined();
  const [id, player] = human!;
  let displayName = player.faction ?? id;
  if (player.faction) {
    const faction = await page.request.get(`/bot/factions/${encodeURIComponent(player.faction)}`);
    if (faction.ok()) {
      const info = (await faction.json()) as { name?: string };
      if (info.name) displayName = info.name;
    }
  }
  return { id, displayName };
}

/* ------------------------------------------------------------------ must-act ------------- */

type Need = { key: string; label: string };

/**
 * Does the game wait for this seat now? Driven by the web-data document from the seat's own
 * perspective: blocking `waitReasons` for the seat (turn, pick, window, offer, combat, setup...),
 * an open pending window addressed to this responder, or an offer owned by this seat. Reaction
 * waits are kept only while the seat is eligible and has not passed it (the projection only
 * carries the seat's own pass flag).
 */
function mustAct(doc: MonkeyDoc, seatId: string): Need | null {
  const state = doc.gameState;
  if (!state) return null;
  if (state.phase === "finished" || state.winner != null) return null;
  const reasons: Need[] = [];
  for (const reason of doc.waitReasons ?? []) {
    if (!reason.blocking || reason.playerId !== seatId) continue;
    if (reason.reasonCode === "react") {
      const held = state.heldPlay;
      const pause = state.reactionPause;
      const heldNeeds =
        held != null && held.eligible.includes(seatId) && !held.passed.includes(seatId);
      const pauseNeeds =
        pause != null && pause.eligible.includes(seatId) && !pause.passed.includes(seatId);
      if (!heldNeeds && !pauseNeeds) continue;
    }
    reasons.push({
      key: `${reason.reasonCode}:${reason.summary}`,
      label: `${reason.reasonCode} (${reason.summary})`,
    });
  }
  const window = state.pendingWindow;
  if (
    window != null &&
    window.isComplete !== true &&
    window.currentResponderId === seatId
  ) {
    reasons.push({
      key: `window:${window.windowType}`,
      label: `pending window ${window.windowType}`,
    });
  }
  for (const offer of state.pendingOffers ?? []) {
    if (offer.playerId === seatId) {
      reasons.push({ key: `offer:${offer.label}`, label: `offer "${offer.label}"` });
    }
  }
  return reasons[0] ?? null;
}

function gameOverReason(doc: MonkeyDoc): string | null {
  const state = doc.gameState;
  if (!state) return null;
  if (state.phase === "finished") return "phase finished";
  if (state.winner != null) return `winner ${state.winner}`;
  const threshold = doc.vpsToWin ?? 10;
  const leader = (doc.playerData ?? []).find((player) => (player.totalVps ?? 0) >= threshold);
  return leader ? `VP threshold (${leader.totalVps ?? 0} >= ${threshold})` : null;
}

/* ------------------------------------------------------------------ controls ------------- */

type Candidate = {
  kind: "button" | "card" | "map";
  name: string;
  x: number;
  y: number;
  /** DOM stamp for buttons/cards; null for map targets (coordinates only). */
  domId: string | null;
};

/**
 * Runs in the browser. Collects the visible, enabled controls of the game's decision surfaces
 * (dialogs / decision zones / phase windows / reaction banners / action panels / hand cards) and
 * the map targets the UI highlights for picking or activating. Chrome and the deny list are
 * filtered out, so only real controls can satisfy the watchdog or be clicked.
 */
function collectCandidates(arg: {
  denySource: string;
  denyFlags: string;
  chromeSource: string;
  chromeFlags: string;
}): Candidate[] {
  const deny = new RegExp(arg.denySource, arg.denyFlags);
  const chrome = new RegExp(arg.chromeSource, arg.chromeFlags);
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  type Checked = Element & { checkVisibility?: (options?: object) => boolean };
  const visible = (el: Element): boolean => {
    const rect = el.getBoundingClientRect();
    if (rect.width < 2 || rect.height < 2) return false;
    if (rect.right < 0 || rect.bottom < 0 || rect.left > vw || rect.top > vh) return false;
    const style = getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") {
      return false;
    }
    const check = (el as Checked).checkVisibility;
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
        // Older Chromium: the computed-style test above already decided.
      }
    }
    return true;
  };
  const textOf = (el: Element | null): string =>
    (el?.textContent ?? "").replace(/\s+/g, " ").trim();
  const nameOf = (el: Element): string => {
    const aria = (el.getAttribute("aria-label") ?? "").trim();
    if (aria) return aria;
    const labelledBy = (el.getAttribute("aria-labelledby") ?? "")
      .split(/\s+/)
      .filter(Boolean);
    const byId = labelledBy
      .map((id) => textOf(document.getElementById(id)))
      .join(" ")
      .trim();
    if (byId) return byId;
    return textOf(el) || (el.getAttribute("title") ?? "").trim();
  };
  const disabled = (el: Element): boolean =>
    (el as HTMLButtonElement).disabled === true ||
    el.getAttribute("aria-disabled") === "true" ||
    el.hasAttribute("data-disabled");
  const classOf = (el: Element): string => el.getAttribute("class") ?? "";
  const ariaNameOf = (el: Element): string => {
    const aria = (el.getAttribute("aria-label") ?? "").trim();
    if (aria) return aria;
    return (el.getAttribute("aria-labelledby") ?? "")
      .split(/\s+/)
      .filter(Boolean)
      .map((id) => textOf(document.getElementById(id)))
      .join(" ")
      .trim();
  };
  const deniedContext = (el: Element): boolean => {
    const dialog = el.closest('[role="dialog"], [data-ds-window]');
    if (dialog !== null && deny.test(ariaNameOf(dialog))) return true;
    return false;
  };
  for (const old of Array.from(document.querySelectorAll("[data-monkey-id]"))) {
    old.removeAttribute("data-monkey-id");
  }
  const out: Candidate[] = [];
  const seen = new Set<string>();
  let nextId = 0;
  const push = (
    kind: Candidate["kind"],
    name: string,
    x: number,
    y: number,
    element: Element | null = null,
  ) => {
    const key = `${kind}|${name}|${Math.round(x / 4)}|${Math.round(y / 4)}`;
    if (seen.has(key)) return;
    seen.add(key);
    let domId: string | null = null;
    if (element !== null && kind !== "map") {
      domId = `${kind}-${nextId}`;
      nextId += 1;
      element.setAttribute("data-monkey-id", domId);
    }
    out.push({ kind, name, x, y, domId });
  };

  const ROOT_SELECTORS = [
    '[role="dialog"]',
    "[data-ds-window]",
    "[data-fullscreen-overlay]",
    "[data-phase-window]",
    "[data-decision-zone]",
    "[data-reaction-window]",
    '[aria-label="Decisions"]',
    '[aria-label="Your actions"]',
    '[aria-label="Your strategy card"]',
    '[aria-label="Objectives you can score"]',
    '[aria-label="Tactical action"]',
    '[aria-label="Space Cannon response"]',
    "[data-production]",
    "#ds-portal-root",
    "#ds-scene-portal-root",
  ];
  const roots = new Set<Element>();
  for (const selector of ROOT_SELECTORS) {
    for (const el of Array.from(document.querySelectorAll(selector))) {
      if (el.id.startsWith("ds-") || visible(el)) roots.add(el);
    }
  }
  const inRoots = (el: Element): boolean => {
    for (const root of roots) {
      if (root === el || root.contains(el)) return true;
    }
    return false;
  };
  const handDock = document.querySelector('[aria-label="Your hand"]');
  const inHandDock = (el: Element): boolean =>
    handDock !== null && (handDock === el || handDock.contains(el));

  const controlSelector =
    "button, [role='button'], a[href], input[type='button'], input[type='submit'], [draggable='true']";
  for (const el of Array.from(document.querySelectorAll(controlSelector))) {
    if (!inRoots(el)) continue;
    if (deniedContext(el)) continue;
    if (el.closest("header, nav:not([aria-label='Your actions']), [role='tablist'], [role='navigation']") !== null) continue;
    const draggableHost = el.closest("[draggable='true']");
    if (inHandDock(el)) {
      // The hand dock only contributes legal draggable cards, never its tool buttons or locked cards.
      if (draggableHost === null) continue;
      if (!visible(draggableHost)) continue;
      const target =
        draggableHost.querySelector<HTMLElement>("button") ?? (draggableHost as HTMLElement);
      const name = nameOf(target);
      if (!name || deny.test(name) || chrome.test(name) || disabled(target)) continue;
      const rect = target.getBoundingClientRect();
      const x = rect.left + rect.width / 2;
      const y = rect.top + rect.height / 2;
      if (x < 1 || y < 1 || x > vw - 1 || y > vh - 1) continue;
      const hit = document.elementFromPoint(x, y);
      if (hit === null || !(target === hit || target.contains(hit))) continue;
      push("card", name, x, y, target);
      continue;
    }
    if (!visible(el) || disabled(el)) continue;
    const name = nameOf(el);
    if (!name || deny.test(name) || chrome.test(name)) continue;
    const rect = el.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    if (x < 1 || y < 1 || x > vw - 1 || y > vh - 1) continue;
    const hit = document.elementFromPoint(x, y);
    if (hit === null || !(el === hit || el.contains(hit))) continue;
    push("button", name, x, y, el);
  }

  /* Map targets the UI highlights: pick outlines/planets, route picks, move highlights and the
     activation crosshair on systems. Clicks land on the tile/planet centre like a player's. */
  const tileOf = (el: Element): Element | null => el.closest('[id^="tile-"]');
  const pushMapPoint = (hitRoot: Element, name: string, x: number, y: number) => {
    if (x < 4 || y < 4 || x > vw - 4 || y > vh - 4) return;
    const hit = document.elementFromPoint(x, y);
    if (hit === null || !(hitRoot === hit || hitRoot.contains(hit))) return;
    push("map", name, x, y);
  };
  const pushMapTile = (tile: Element, name: string) => {
    if (!visible(tile)) return;
    const rect = tile.getBoundingClientRect();
    pushMapPoint(tile, name, rect.left + rect.width / 2, rect.top + rect.height / 2);
  };
  for (const svg of Array.from(document.querySelectorAll("svg"))) {
    const cls = classOf(svg);
    if (cls.includes("mapPickHex") || cls.includes("moveHighlight")) {
      const tile = tileOf(svg);
      if (tile !== null) {
        pushMapTile(
          tile,
          `${cls.includes("mapPickHex") ? "pick" : "move"} ${tile.id}`,
        );
      }
    }
  }
  for (const circle of Array.from(document.querySelectorAll("[data-planet-circle]"))) {
    if (!classOf(circle).includes("mapPickPlanet")) continue;
    if (!visible(circle)) continue;
    const rect = circle.getBoundingClientRect();
    const tile = tileOf(circle) ?? circle;
    pushMapPoint(
      tile,
      `planet ${circle.getAttribute("data-search-key") ?? "target"}`,
      rect.left + rect.width / 2,
      rect.top + rect.height / 2,
    );
  }
  for (const el of Array.from(document.querySelectorAll("[data-route-pick]"))) {
    pushMapTile(el, `route ${el.id}`);
  }
  for (const tile of Array.from(document.querySelectorAll('[id^="tile-"]'))) {
    if (!visible(tile)) continue;
    if (getComputedStyle(tile).cursor === "crosshair") {
      pushMapTile(tile, `activate ${tile.id}`);
    }
  }
  return out;
}

/**
 * Runs in the browser right before a click. Re-resolves the stamped button/card: it must still
 * exist, be visible and enabled, keep the same accessible name and still own its centre point
 * (not covered). Returns its current centre, or why the candidate is skipped (stale snapshot).
 */
function validateCandidate(arg: {
  domId: string;
  kind: Candidate["kind"];
  name: string;
  denySource: string;
  denyFlags: string;
  chromeSource: string;
  chromeFlags: string;
}): { ok: boolean; x?: number; y?: number; reason?: string } {
  const deny = new RegExp(arg.denySource, arg.denyFlags);
  const chrome = new RegExp(arg.chromeSource, arg.chromeFlags);
  const el = document.querySelector(`[data-monkey-id="${arg.domId}"]`);
  if (el === null || !el.isConnected) return { ok: false, reason: "gone" };
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  type Checked = Element & { checkVisibility?: (options?: object) => boolean };
  const visible = (node: Element): boolean => {
    const rect = node.getBoundingClientRect();
    if (rect.width < 2 || rect.height < 2) return false;
    if (rect.right < 0 || rect.bottom < 0 || rect.left > vw || rect.top > vh) return false;
    const style = getComputedStyle(node);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") {
      return false;
    }
    const check = (node as Checked).checkVisibility;
    if (typeof check === "function") {
      try {
        if (
          !check.call(node, {
            opacityProperty: true,
            visibilityProperty: true,
            contentVisibilityAuto: true,
          })
        ) {
          return false;
        }
      } catch {
        // Older Chromium: the computed-style test above already decided.
      }
    }
    return true;
  };
  const textOf = (node: Element | null): string =>
    (node?.textContent ?? "").replace(/\s+/g, " ").trim();
  const nameOf = (node: Element): string => {
    const aria = (node.getAttribute("aria-label") ?? "").trim();
    if (aria) return aria;
    const byId = (node.getAttribute("aria-labelledby") ?? "")
      .split(/\s+/)
      .filter(Boolean)
      .map((id) => textOf(document.getElementById(id)))
      .join(" ")
      .trim();
    if (byId) return byId;
    return textOf(node) || (node.getAttribute("title") ?? "").trim();
  };
  const disabled = (node: Element): boolean =>
    (node as HTMLButtonElement).disabled === true ||
    node.getAttribute("aria-disabled") === "true" ||
    node.hasAttribute("data-disabled");

  if (arg.kind === "card") {
    const host = el.closest("[draggable='true']");
    if (host === null || !visible(host)) return { ok: false, reason: "card no longer draggable" };
  }
  if (!visible(el)) return { ok: false, reason: "hidden" };
  if (disabled(el)) return { ok: false, reason: "disabled" };
  const name = nameOf(el);
  if (name !== arg.name) return { ok: false, reason: `name changed to "${name}"` };
  if (deny.test(name) || chrome.test(name)) return { ok: false, reason: "now denied/chrome" };
  const rect = el.getBoundingClientRect();
  const x = rect.left + rect.width / 2;
  const y = rect.top + rect.height / 2;
  if (x < 1 || y < 1 || x > vw - 1 || y > vh - 1) {
    return { ok: false, reason: "off viewport" };
  }
  const hit = document.elementFromPoint(x, y);
  if (hit === null || !(el === hit || el.contains(hit))) {
    return { ok: false, reason: "covered" };
  }
  return { ok: true, x, y };
}

/* ------------------------------------------------------------------ failure bundle ------ */

type FailedRequest = {
  method: string;
  url: string;
  status: number;
  detail: string | null;
};

type ActionRecord = {
  atMs: number;
  kind: Candidate["kind"];
  name: string;
  need: string | null;
};

/**
 * Watch page responses for any status >= 400 (failed app requests behind a console error / a
 * 422 rejection) with the server's `detail` head; settled() awaits pending body reads.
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
    let url = response.url();
    try {
      const parsed = new URL(url);
      for (const key of [...parsed.searchParams.keys()]) {
        if (key.toLowerCase().includes("token")) parsed.searchParams.set(key, "REDACTED");
      }
      url = `${parsed.pathname}${parsed.search}`;
    } catch {
      // Keep the raw URL when it cannot be parsed.
    }
    const record: FailedRequest = {
      method: response.request().method(),
      url,
      status,
      detail: null,
    };
    failed.push(record);
    const read = (async () => {
      try {
        const text = await response.text();
        let detail = text.trim();
        try {
          const body = JSON.parse(text) as { detail?: unknown };
          if (body?.detail !== undefined) {
            detail =
              typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
          }
        } catch {
          // Not JSON: keep the body head.
        }
        record.detail = detail.replace(/\s+/g, " ").slice(0, 300) || null;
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

type SaveFact = { name: string | null; path: string | null; error: string | null };

async function copyCurrentSave(page: Page, outDir: string): Promise<SaveFact> {
  try {
    const response = await page.request.get("/bot/saves");
    if (!response.ok()) {
      return { name: null, path: null, error: `GET /bot/saves -> ${response.status()}` };
    }
    const body = (await response.json()) as {
      saves?: { name: string; current?: boolean }[];
    };
    const saves = body.saves ?? [];
    const entry = saves.find((save) => save.current) ?? saves[0];
    if (!entry) return { name: null, path: null, error: "GET /bot/saves listed no save" };
    const source = path.join(SAVES_DIR, entry.name);
    if (!fs.existsSync(source)) {
      return { name: entry.name, path: null, error: `save file not found: ${source}` };
    }
    const destination = path.join(outDir, "failure.db");
    fs.copyFileSync(source, destination);
    return { name: entry.name, path: destination, error: null };
  } catch (error) {
    return { name: null, path: null, error: error instanceof Error ? error.message : String(error) };
  }
}

function webDataExcerpt(doc: MonkeyDoc | null, seatId: string) {
  if (doc === null) return null;
  const state = doc.gameState;
  return {
    phase: state?.phase ?? null,
    activePlayer: state?.activePlayer ?? null,
    activeTurnPlayer: state?.activeTurnPlayer ?? null,
    speaker: state?.speaker ?? null,
    winner: state?.winner ?? null,
    round: doc.gameRound ?? null,
    vpsToWin: doc.vpsToWin ?? null,
    setup: state?.setup
      ? {
          stage: state.setup.stage,
          chooserId: state.setup.chooserId ?? null,
          pending: state.setup.pending ?? [],
          ready: state.setup.ready ?? [],
          candidates: state.setup.candidates ?? [],
          home: state.setup.home
            ? {
                ready: state.setup.home.ready ?? false,
                techAmount: state.setup.home.techAmount ?? 0,
                techChosen: state.setup.home.techChosen ?? [],
              }
            : null,
        }
      : null,
    pendingWindow: state?.pendingWindow ?? null,
    pendingOffers: state?.pendingOffers ?? [],
    heldPlay: state?.heldPlay
      ? {
          key: state.heldPlay.key ?? null,
          playerId: state.heldPlay.playerId,
          cardId: state.heldPlay.cardId,
          eligible: state.heldPlay.eligible,
          passed: state.heldPlay.passed,
        }
      : null,
    reactionPause: state?.reactionPause
      ? {
          key: state.reactionPause.key,
          label: state.reactionPause.label,
          eligible: state.reactionPause.eligible,
          passed: state.reactionPause.passed,
        }
      : null,
    pendingStrategy: state?.pendingStrategy ?? null,
    activeCombat: state?.activeCombat ?? null,
    activeInvasion: state?.activeInvasion ?? null,
    activeExploration: state?.activeExploration ?? null,
    productionGrant: state?.productionGrant ?? null,
    strategyPickCount: state?.strategyPickCount ?? null,
    waitReasons: doc.waitReasons ?? [],
    seat: (doc.playerData ?? []).filter((player) => player.discordId === seatId),
    players: (doc.playerData ?? []).map((player) => ({
      id: player.discordId,
      faction: player.faction,
      color: player.color,
      displayName: player.displayName ?? null,
      playerName: player.playerName ?? null,
      controlType: player.controlType ?? null,
      active: player.active ?? false,
      passed: player.passed ?? false,
      totalVps: player.totalVps ?? 0,
    })),
  };
}

const sleep = (ms: number): Promise<void> =>
  new Promise((resolve) => {
    setTimeout(resolve, ms);
  });

/* ------------------------------------------------------------------ the run -------------- */

async function runMonkey(page: Page, fixtureErrors: string[], game: GameSpec): Promise<void> {
  const minutes = positiveNumber("MONKEY_MINUTES", 30);
  const actMs = positiveNumber("MONKEY_ACT_MS", 15_000);
  const stallMs = positiveNumber("MONKEY_STALL_MS", 120_000);
  const seed = monkeySeed();
  const rng = mulberry32(seed);
  const outDir = path.join(OUT_ROOT, game.id);
  fs.mkdirSync(outDir, { recursive: true });

  const startedAt = Date.now();
  const deadline = startedAt + Math.round(minutes * 60_000);
  const decisions = new Map<string, number>();
  let actions = 0;
  let lastDoc: MonkeyDoc | null = null;
  let lastDocSeq: number | null = null;
  let lastDocAt = 0;
  let lastSeq: number | null = null;
  let lastProgressAt = startedAt;
  let needKey: string | null = null;
  let needProgressSince: number | null = null;
  let noControlSince: number | null = null;
  let nonProgressClicks = 0;
  const progressTried = new Set<string>();
  let lastCandidates: Candidate[] = [];
  let lastNeed: Need | null = null;
  let errorCursor = 0;
  let seatIdSafe = "";
  let startupMs: number | null = null;
  const failedWatch = watchFailedRequests(page);
  const recentActions: ActionRecord[] = [];

  const writeSummary = (outcome: string, extra?: Record<string, unknown>): void => {
    const summary = {
      game: game.id,
      gameSeed: game.seed,
      monkeySeed: seed,
      outcome,
      durationMs: Date.now() - startedAt,
      startupMs,
      actions,
      decisions: Object.fromEntries(decisions),
      ...extra,
    };
    fs.writeFileSync(path.join(outDir, "summary.json"), JSON.stringify(summary, null, 2));
    console.log(
      `[monkey] ${game.id} ${outcome} in ${Math.round(summary.durationMs / 1000)}s ` +
        `actions=${actions} decisions=${JSON.stringify(summary.decisions)}`,
    );
  };

  const writeFailure = async (
    reason: string,
    message: string,
    extra?: Record<string, unknown>,
  ): Promise<never> => {
    const png = path.join(outDir, "failure.png");
    let screenshotError: string | null = null;
    try {
      await page.screenshot({ path: png });
    } catch (error) {
      screenshotError = error instanceof Error ? error.message : String(error);
    }
    const screenshotPath = screenshotError === null ? png : null;
    await failedWatch.settled();
    const save = await copyCurrentSave(page, outDir);
    const json = path.join(outDir, "failure.json");
    const document = {
      game: game.id,
      gameSeed: game.seed,
      monkeySeed: seed,
      reason,
      message,
      at: new Date().toISOString(),
      durationMs: Date.now() - startedAt,
      startupMs,
      actions,
      decisions: Object.fromEntries(decisions),
      url: page.url(),
      need: lastNeed,
      webData: webDataExcerpt(lastDoc, seatIdSafe),
      visibleControls: lastCandidates.map((candidate) => ({
        kind: candidate.kind,
        name: candidate.name,
      })),
      recentActions: recentActions.slice(-30),
      failedRequests: failedWatch.failed.slice(-30),
      errors: fixtureErrors.slice(),
      save,
      screenshot: screenshotPath,
      screenshotError,
      ...extra,
    };
    fs.writeFileSync(json, JSON.stringify(document, null, 2));
    writeSummary(`failed:${reason}`, {
      failure: json,
      screenshot: screenshotPath,
      screenshotError,
      save,
    });
    throw new Error(
      `[monkey] ${game.id}: ${reason}: ${message} ` +
        `(screenshot: ${screenshotPath ?? `failed: ${screenshotError}`}, ` +
        `save: ${save.path ?? save.error}, report: ${json})`,
    );
  };

  await page.addInitScript(() => {
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem("ti4_settings", JSON.stringify({ ...current, adminFastMode: true }));
    localStorage.setItem("tutorial:tips-off", "1");
  });
  await page.setViewportSize({ ...VIEWPORT });

  const players: Record<string, string | boolean>[] = [
    { control_type: "HUMAN" },
    ...Array.from({ length: game.players - 1 }, () => ({
      control_type: "BOT",
      difficulty: "EASY",
    })),
  ];
  const created = await page.request.post("/bot/game/new", {
    data: { players, pax: game.pax, random_map: true, seed: game.seed },
  });
  expect(created.ok(), `POST /bot/game/new for ${game.id}: ${await created.text()}`).toBe(true);

  const humanSeat = await fetchHumanSeat(page);
  seatIdSafe = humanSeat.id;

  await page.goto("/game");
  await page
    .getByRole("button", { name: "Skip", exact: true })
    .click({ timeout: 3_000 })
    .catch(() => undefined);
  // The viewer shows its loading state until the browser's own web-data arrives; wait for the
  // table (or the setup dialog) so the watchdog clock starts only once the UI had a chance to draw.
  await page
    .waitForFunction(
      () => {
        const text = document.body.textContent ?? "";
        if (text.includes("ACQUIRING GAME STATE")) return false;
        return (
          document.querySelector('[role="dialog"][aria-label="Game setup"]') !== null ||
          document.querySelector('[aria-label="Your hand"]') !== null
        );
      },
      null,
      { timeout: 180_000 },
    )
    .catch(() => undefined);

  // Close the auto-opened faction briefing whenever it appears (it can cover the setup window).
  const briefing = page.getByRole("dialog", { name: humanSeat.displayName, exact: true });
  const closeBriefingIfOpen = async (): Promise<void> => {
    if (!(await briefing.isVisible().catch(() => false))) return;
    await briefing
      .getByRole("button", { name: "Close", exact: true })
      .click({ timeout: 2_000 })
      .catch(() => undefined);
  };
  await closeBriefingIfOpen();
  startupMs = Date.now() - startedAt;

  while (Date.now() < deadline) {
    if (fixtureErrors.length > errorCursor) {
      await sleep(300);
      errorCursor = fixtureErrors.length;
      await writeFailure("page-error", fixtureErrors.slice(0, 8).join(" | "));
    }
    await closeBriefingIfOpen();
    const now = Date.now();
    const seq = await fetchSeq(page).catch(() => null);
    const seqAdvanced = seq !== null && lastSeq !== null && seq !== lastSeq;
    if (seq !== null && seq !== lastSeq) {
      lastSeq = seq;
      lastProgressAt = now;
    }
    if (
      lastDoc === null ||
      seq !== lastDocSeq ||
      now - lastDocAt >= WEB_DATA_MAX_AGE_MS
    ) {
      const doc = await fetchWebData(page, seatIdSafe).catch(() => null);
      if (doc !== null) {
        lastDoc = doc;
        lastDocSeq = seq;
        lastDocAt = now;
      }
    }
    const doc = lastDoc;
    if (doc === null) {
      await sleep(POLL_MS);
      continue;
    }
    const over = gameOverReason(doc);
    if (over !== null) {
      writeSummary("finished", { end: over });
      return;
    }

    lastCandidates = await page
      .evaluate(collectCandidates, {
        denySource: DENY_CONTROL_NAMES.source,
        denyFlags: DENY_CONTROL_NAMES.flags,
        chromeSource: CHROME_CONTROL_NAMES.source,
        chromeFlags: CHROME_CONTROL_NAMES.flags,
      })
      .catch((error: unknown) => {
        console.log(`[monkey] ${game.id} candidate collection failed: ${String(error)}`);
        return [] as Candidate[];
      });

    const need = mustAct(doc, seatIdSafe);
    lastNeed = need;
    if (need !== null) {
      const needTransitioned = needKey !== need.key;
      if (needTransitioned) {
        needKey = need.key;
        needProgressSince = now;
        noControlSince = null;
        nonProgressClicks = 0;
        progressTried.clear();
        lastProgressAt = now;
        decisions.set(need.key, (decisions.get(need.key) ?? 0) + 1);
        console.log(`[monkey] ${game.id} must act: ${need.label}`);
      } else if (seqAdvanced) {
        // Real progress only: the state moved on while the same need stays open.
        needProgressSince = now;
        nonProgressClicks = 0;
        progressTried.clear();
      }
      if (lastCandidates.length === 0) {
        // Watchdog (a): must act but no enabled control is visible for MONKEY_ACT_MS.
        if (noControlSince === null) noControlSince = now;
        if (now - noControlSince >= actMs) {
          await writeFailure(
            "watchdog",
            `no enabled control visible for ${need.label} within ${actMs} ms`,
          );
        }
        await sleep(POLL_MS);
        continue;
      }
      noControlSince = null;
      // Watchdog (b): controls are visible but real progress did not arrive for MONKEY_STALL_MS.
      if (now - (needProgressSince ?? now) >= stallMs) {
        const controls = lastCandidates
          .slice(0, 5)
          .map((candidate) => `${candidate.kind}:${candidate.name}`)
          .join(", ");
        const tried =
          progressTried.size > 0 ? [...progressTried].join(", ") : "none";
        await writeFailure(
          "watchdog",
          `no progress for ${need.label} within ${stallMs} ms while controls stayed visible (${controls}); commit-set clicks tried: ${tried}`,
        );
      }
      // Pick uniformly among the visible controls with the seeded RNG; after K non-progress
      // clicks prefer commit-set controls when any are visible, so (b) cannot blame a stall
      // before the seat's own progress controls were tried.
      let pool = lastCandidates;
      if (nonProgressClicks >= PROGRESS_BIAS_AFTER) {
        const preferred = lastCandidates.filter((candidate) =>
          isProgressControl(candidate.name),
        );
        if (preferred.length > 0) pool = preferred;
      }
      const chosen = pool[Math.floor(rng() * pool.length)];
      let clickX = chosen.x;
      let clickY = chosen.y;
      if (chosen.domId !== null) {
        // Re-resolve right before the click: the snapshot may be stale (gone, disabled, renamed
        // or covered); skip it instead of clicking whatever now sits at the old coordinates.
        const resolved = await page
          .evaluate(validateCandidate, {
            domId: chosen.domId,
            kind: chosen.kind,
            name: chosen.name,
            denySource: DENY_CONTROL_NAMES.source,
            denyFlags: DENY_CONTROL_NAMES.flags,
            chromeSource: CHROME_CONTROL_NAMES.source,
            chromeFlags: CHROME_CONTROL_NAMES.flags,
          })
          .catch(
            (): { ok: boolean; x?: number; y?: number; reason?: string } => ({
              ok: false,
              reason: "validation error",
            }),
          );
        if (!resolved.ok || resolved.x === undefined || resolved.y === undefined) {
          await sleep(POLL_MS);
          continue;
        }
        clickX = resolved.x;
        clickY = resolved.y;
      }
      recentActions.push({
        atMs: now - startedAt,
        kind: chosen.kind,
        name: chosen.name,
        need: need.label,
      });
      if (recentActions.length > 50) recentActions.shift();
      await page.mouse.move(clickX, clickY).catch(() => undefined);
      await page.mouse.click(clickX, clickY).catch(() => undefined);
      actions += 1;
      nonProgressClicks += 1;
      if (isProgressControl(chosen.name)) progressTried.add(chosen.name);
      await sleep(CLICK_SETTLE_MS);
      continue;
    }

    needKey = null;
    needProgressSince = null;
    noControlSince = null;
    nonProgressClicks = 0;
    progressTried.clear();
    if (now - lastProgressAt >= STALL_MS) {
      await writeFailure(
        "stall",
        `no state change for ${Math.round((now - lastProgressAt) / 1000)} s`,
      );
    }
    await sleep(POLL_MS);
  }

  writeSummary("time-budget");
}

/* ------------------------------------------------------------------ registration ---------- */

test.describe.configure({ mode: "serial" });

for (const game of selectedGames()) {
  test(`monkey ${game.id}`, async ({ page, errors }) => {
    await runMonkey(page, errors, game);
  });
}
