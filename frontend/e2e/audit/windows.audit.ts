/*
 * T-0256 — the decision-window screenshot sweep.
 *
 * One test per saved game in `fuzz_reports/windows/{official,flows,pax}/index.json` (T-0252,
 * T-0258, T-0253): `POST /saves/load` on the isolated E2E backend (`scripts/e2e_server.py
 * --seed-saves`, temporary saves dir — the user's `saves/` is never touched), open the table with
 * `page.goto("/game")`, then at 2560x1440, 1920x1080, 1366x768 and 1280x720 check the visible
 * decision windows and
 * photograph the screen into `fuzz_reports/windows/shots/<content>/<save>__<width>.png`.
 *
 * The checks (per ticket): the window is visible and inside the viewport; nothing else covers it at
 * its centre or at its primary button (`elementFromPoint`); it has an accessible name, a visible
 * title and at least one enabled action; no text inside is clipped and no text is under 12 px; no
 * JS/console error (the shared `watchErrors` collector). T-0443 adds three layout checks (the
 * 2026-12-09 window-layout rule), judged by the pure helpers in `./windowChecks`: `banner-top-slot`
 * (a visible `[data-reaction-banner]` starts at or above `--map-viewport-top + 40px` and is not
 * covered at its centre or its buttons; a banner portaled into a window's offered row,
 * `data-in-row`, is position-exempt but still not-covered-checked), `stacked` (a decision dialog
 * below another decision dialog whose header is still visible — it should be minimised to a pill;
 * a full-screen overlay below a modal is exempt) and `no-clipped-button` (every enabled button or
 * link inside a decision window lies fully inside the box its clipping ancestors leave visible,
 * or the ancestor clipping the cut edge scrolls on that axis far enough to reveal it). T-0523
 * adds `centred`: a `[data-fullscreen-overlay]` panel (its first dialog child, else its single
 * content child, else the full scene itself) and every centred (non-floating) AppModal/ds
 * dialog sits within 24px of the free area's centre per axis it does not fill — free area
 * horizontally the viewport, vertically from `max(--map-viewport-top, --banner-slot-h)` to the
 * bottom. Docked windows on purpose (the strategy `.topDock`, the Decisions column, banners)
 * are not measured. Failures are FINDINGS: they are written to
 * the sidecar JSON (`<save>__<width>.json`), the gallery and WINDOWS.md, never hidden by a skip, and
 * never fail the run. The run fails only when the tooling is broken — `test.afterAll` asserts that
 * snapshots were generated, at least one window rendered and at least one screenshot was taken.
 *
 * The backend runs in local (host) mode: every seat's decision window is visible on screen, so the
 * index `seat` is recorded as metadata rather than used to switch seats. One exception (T-0455):
 * a key carrying `board=heavy-tokens` also opens the Player tab, so its shot shows the viewer's
 * command-sheet token piles (the decision overlays mount outside the tabs and stay visible).
 * `adminFastMode` (the
 * Settings → Testing switch that skips intro/replay cinematics) and the persisted "tips off" flag
 * are set before the app boots, so a screenshot shows the window at rest, not a transition.
 *
 * `AUDIT_ONLY=<a,b,...>` narrows the run to keys/files containing any of the tokens (debugging; the
 * full sweep is the default).
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { test as base, expect, type BrowserContext, type Page } from "@playwright/test";
import { watchErrors } from "../fixtures";
import {
  evaluateBannerTopSlot,
  evaluateBannerWidths,
  evaluateCentred,
  evaluateClippedButtons,
  evaluateRowAlignment,
  evaluateSideInsets,
  evaluateStacked,
  parseViewportTopPx,
  reactionBannerMarker,
  type BandFact,
  type ButtonClipFact,
  type LayoutFinding,
  type RectLike,
  type RowFact,
  type RowItemFact,
  type SideInsetFact,
  type StackedCandidate,
} from "./windowChecks";

const FRONTEND_PORT = Number(process.env.E2E_FRONTEND_PORT || 5273);
const BASE_URL = `http://localhost:${FRONTEND_PORT}`;

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, "../../..");
const WINDOWS = path.join(REPO, "fuzz_reports", "windows");
const SHOTS = path.join(WINDOWS, "shots");

const SIZES = [
  { width: 2560, height: 1440 },
  { width: 1920, height: 1080 },
  { width: 1366, height: 768 },
  { width: 1280, height: 720 },
] as const;

const MIN_FONT_PX = 12;

/* ---------------------------------------------------------------- index reading --------------- */

type Variant = {
  file?: string;
  content?: string;
  game_content?: string;
  seat?: string;
  seats?: string[];
  scenario?: string;
  phase?: string;
  round?: number;
  step?: number;
};

type Entry = {
  seat?: string;
  seats?: string[];
  phase?: string;
  round?: number;
  step?: number;
  files?: string[];
  variants?: Variant[];
};

type IndexDoc = { content?: string; keys?: Record<string, Entry> };

type Snapshot = {
  /** Index folder: `official`, `flows`, `pax` (the sweep's grouping and shots/ subdirectory). */
  content: string;
  /** The decision-window key (T-0252 format). */
  key: string;
  file: string;
  /** Content set the save was written with (`official` / `pax-1.0`); the server re-derives it. */
  gameContent: string;
  seat: string | null;
  seats: string[];
  scenario: string | null;
  phase: string | null;
  round: number | null;
};

function readIndex(content: string): IndexDoc | null {
  const file = path.join(WINDOWS, content, "index.json");
  if (!fs.existsSync(file)) return null;
  return JSON.parse(fs.readFileSync(file, "utf8")) as IndexDoc;
}

function variantsOf(entry: Entry): Variant[] {
  if (entry.variants && entry.variants.length > 0) return entry.variants;
  return (entry.files ?? []).map((file) => ({ file }));
}

function collectSnapshots(): { snapshots: Snapshot[]; missing: string[] } {
  const snapshots: Snapshot[] = [];
  const missing: string[] = [];
  const seen = new Set<string>();
  for (const content of ["official", "flows", "pax"]) {
    const doc = readIndex(content);
    if (doc === null) {
      missing.push(content);
      continue;
    }
    for (const [key, entry] of Object.entries(doc.keys ?? {})) {
      for (const variant of variantsOf(entry)) {
        const file = variant.file;
        if (!file) continue;
        const id = `${content}/${file}`;
        if (seen.has(id)) continue;
        seen.add(id);
        snapshots.push({
          content,
          key,
          file,
          gameContent: variant.game_content ?? variant.content ?? content,
          seat: variant.seat ?? entry.seat ?? null,
          seats: variant.seats ?? entry.seats ?? [],
          scenario: variant.scenario ?? null,
          phase: variant.phase ?? entry.phase ?? null,
          round: variant.round ?? entry.round ?? null,
        });
      }
    }
  }
  return { snapshots, missing };
}

/* ---------------------------------------------------------------- page inspection -------------- */

type WindowCheck = { name: string; ok: boolean; detail?: string; dx?: number; dy?: number };

/** T-0523 `centred` fact: the panel to measure, judged in Node against the free area. */
type CentredFact = {
  kind: "fullscreen-overlay" | "centred-modal";
  panel: RectLike;
};

type WindowInspection = {
  /** Accessible name (may be empty — that is one of the checks). */
  label: string;
  role: string | null;
  /** Which marker matched this root (for the report). */
  marker: string;
  rect: RectLike;
  checks: WindowCheck[];
  /** Plain facts for the T-0443 checks, judged in Node by `./windowChecks` (see `finalizeReport`). */
  facts?: {
    /** This root matches a decision-dialog marker (not the banner slot / strategy table). */
    isDecisionDialog: boolean;
    /** This root is a full-screen overlay (exempt as the lower window of `stacked`). */
    isFullscreenOverlay: boolean;
    /** Other decision windows found on top of this one at its centre / primary action. */
    stackedCandidates: StackedCandidate[];
    /** Every enabled button inside the window with its visible (scroll-clipped) box. */
    buttons: ButtonClipFact[];
    /** T-0523: the centred panel to measure, or `null` for windows docked on purpose. */
    centred: CentredFact | null;
  };
};

/** A visible reaction / held-play banner, wherever it is mounted (even inside a full-screen window). */
type BannerFact = {
  label: string;
  top: number;
  /** Portaled into a window's offered row (`data-in-row`, e.g. the Council status row). */
  inRow: boolean;
  /** Elements covering the banner at its centre or one of its buttons (already labelled). */
  coveringHits: string[];
};

type PageInspection = {
  viewport: { width: number; height: number };
  candidates: number;
  windows: WindowInspection[];
  /** Did an element matching the requested expected-surface marker exist? `null` = none requested. */
  expectedSeen: boolean | null;
  /** Visible `[data-reaction-banner]` elements on the page (T-0443 `banner-top-slot`). */
  banners?: BannerFact[];
  /** Computed `top` of a probe using `var(--map-viewport-top)` (raw CSS, parsed in Node). */
  viewportTopCss?: string | null;
  /** Computed `top` of a probe using `var(--banner-slot-h, 0px)` (raw CSS, parsed in Node). */
  bannerSlotCss?: string | null;
  /** T-0668 layout facts, judged in Node into warning findings: rows, insets, band widths. */
  rows?: RowFact[];
  sideInsets?: SideInsetFact[];
  bands?: BandFact[];
};

type InspectArg = { minFontPx: number; marker: Marker | null };

/** What the key's primary surface must show: a root selector and, when needed, a text it contains. */
type Marker = { selector: string; text: string | null };

/**
 * Runs in the browser. Finds the roots that mark a decision window in the DOM
 * (`data-decision-zone` / `data-phase-window` / `data-fullscreen-overlay` /
 * `data-reaction-banner` / `role=dialog` / the strategy-card table), drops the ones nested inside
 * another window, and checks each one.
 */
function inspectWindows(arg: InspectArg): PageInspection {
  const EPS = 1.5;
  const MARKERS = [
    "[data-fullscreen-overlay]",
    "[data-phase-window]",
    "[data-decision-zone]",
    "[data-reaction-banner]",
    "[role='dialog']",
    "[aria-label='Strategy Cards on the table']",
  ];
  const JOINED = MARKERS.join(",");
  /* Decision dialogs proper, for the T-0443 `stacked` check: every marker root except the banner
     slot and the strategy-card table. */
  const DIALOG_JOINED =
    "[data-fullscreen-overlay], [data-phase-window], [data-decision-zone], [role='dialog']";
  const ACTION =
    "button, [role='button'], a[href], input[type='button'], input[type='submit'], [draggable='true']";
  const CHROME_ACTION =
    /^(minimi[sz]e|close|dismiss|hide\b|show (details|full text|less|more)|fewer notes|more notes?|\+\d+ more)/i;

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

  const accessibleName = (el: Element): string => {
    const label = (el.getAttribute("aria-label") ?? "").trim();
    if (label) return label;
    const ids = (el.getAttribute("aria-labelledby") ?? "").split(/\s+/).filter(Boolean);
    return ids
      .map((id) => text(document.getElementById(id)))
      .join(" ")
      .replace(/\s+/g, " ")
      .trim();
  };

  const disabled = (el: Element): boolean =>
    el.hasAttribute("disabled") ||
    el.getAttribute("aria-disabled") === "true" ||
    (el as HTMLButtonElement).disabled === true;

  const rectOf = (el: Element) => {
    const r = el.getBoundingClientRect();
    return { x: r.left, y: r.top, width: r.width, height: r.height };
  };

  /* The visible roots, outermost only: a frame inside a dialog reports as the dialog. */
  const raw = Array.from(document.querySelectorAll(JOINED)).filter(visible);
  let roots = raw.filter((el) => !raw.some((other) => other !== el && other.contains(el)));

  /* The expected surface may be a decision panel outside the generic markers (the tactical
     action / Space Cannon plates are HUD panels). Check it too when the key names it. */
  if (arg.marker !== null) {
    const extra = Array.from(document.querySelectorAll(arg.marker.selector)).filter(
      (el) =>
        visible(el) &&
        (arg.marker?.text === null ||
          arg.marker?.text === undefined ||
          text(el).toLowerCase().includes(arg.marker.text)),
    );
    const merged = [...roots];
    for (const el of extra) {
      if (merged.some((root) => root === el || root.contains(el))) continue;
      merged.push(el);
    }
    roots = merged.filter((el) => !merged.some((other) => other !== el && other.contains(el)));
  }

  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const expectedSeen =
    arg.marker === null
      ? null
      : Array.from(document.querySelectorAll(arg.marker.selector)).some(
          (el) =>
            visible(el) &&
            (arg.marker?.text === null ||
              arg.marker?.text === undefined ||
              text(el).toLowerCase().includes(arg.marker.text)),
        );

  const windows: WindowInspection[] = roots.map((root) => {
    const checks: WindowCheck[] = [];
    const rect = rectOf(root);
    const name = accessibleName(root);
    const marker = MARKERS.find((selector) => root.matches(selector)) ?? root.tagName.toLowerCase();

    checks.push({
      name: "visible",
      ok: visible(root),
      detail: `${Math.round(rect.width)}x${Math.round(rect.height)} at ${Math.round(rect.x)},${Math.round(rect.y)}`,
    });

    const inside =
      rect.x >= -EPS &&
      rect.y >= -EPS &&
      rect.x + rect.width <= vw + EPS &&
      rect.y + rect.height <= vh + EPS;
    checks.push({
      name: "in-viewport",
      ok: inside,
      detail: inside
        ? `${Math.round(rect.width)}x${Math.round(rect.height)} fits ${vw}x${vh}`
        : `${Math.round(rect.x)},${Math.round(rect.y)} ${Math.round(rect.width)}x${Math.round(rect.height)} vs viewport ${vw}x${vh}`,
    });

    /* Actions and the primary one (a button, a draggable card — anything clickable and enabled). */
    const actions = Array.from(root.querySelectorAll(ACTION)).filter(
      (el) => visible(el) && !disabled(el),
    );
    const primary =
      actions.find(
        (el) => !CHROME_ACTION.test((el.getAttribute("aria-label") ?? text(el)).trim()),
      ) ?? actions[0];

    checks.push({
      name: "enabled-action",
      ok: actions.length > 0,
      detail:
        actions.length === 0
          ? "no visible enabled button, link or draggable card"
          : `${actions.length}: ${actions
              .slice(0, 4)
              .map((el) => (el.getAttribute("aria-label") ?? text(el)).slice(0, 40))
              .join(" | ")}`,
    });

    checks.push({
      name: "accessible-name",
      ok: name.length > 0,
      detail: name || "no aria-label / aria-labelledby",
    });

    /* Visible title: a heading, a title-ish element, or the accessible name (or its first
       phrase, the part before the colon) shown as visible text. */
    const heading = Array.from(
      root.querySelectorAll(
        "h1, h2, h3, h4, h5, h6, [role='heading'], [class*='title'], [class*='heading']",
      ),
    ).find((el) => visible(el) && text(el).length > 0 && text(el).length < 120);
    const phrase = name.split(/[:,]/)[0]?.trim().toLowerCase() ?? "";
    const body = text(root).toLowerCase();
    const shownName =
      name.length > 0 && body.includes(name.toLowerCase())
        ? name
        : phrase.length >= 4 && body.includes(phrase)
          ? (name.split(/[:,]/)[0] ?? "").trim()
          : "";
    const title = heading ? text(heading) : shownName;
    checks.push({
      name: "visible-title",
      ok: title.length > 0,
      detail: title.slice(0, 80) || "no heading and the name is not shown as text",
    });

    /* Covered by another element at the centre and at the primary button.
       Another DECISION window on top is stacking the player is meant to answer in order, not an
       obstruction; anything else (HUD, hand dock, a tooltip, a map bubble) is a real covering.
       (Whether that stacking is a defect — both decision dialogs, lower header still visible —
       is the separate T-0443 `stacked` check, judged in Node from the facts collected here.) */
    const hits: string[] = [];
    const stacked: string[] = [];
    const stackedCandidates: StackedCandidate[] = [];
    const probe = (x: number, y: number, where: string) => {
      if (x < 0 || y < 0 || x > vw - 1 || y > vh - 1) return;
      const hit = document.elementFromPoint(x, y);
      if (hit === null) return;
      if (hit === root || root.contains(hit)) return;
      const covering = hit.closest(JOINED);
      const label = covering
        ? accessibleName(covering) || text(covering).slice(0, 40)
        : text(hit).slice(0, 40);
      if (covering !== null && covering !== root && !root.contains(covering)) {
        stacked.push(`${where}: "${label}"`);
        stackedCandidates.push({
          coveringLabel: label,
          coveringRect: rectOf(covering),
          coveringIsDecisionDialog: covering.matches(DIALOG_JOINED),
          headerRect: heading ? rectOf(heading) : null,
          headerVisible: heading ? visible(heading) : false,
        });
        return;
      }
      hits.push(`${where}: ${hit.tagName.toLowerCase()}${label ? ` "${label}"` : ""}`);
    };
    probe(rect.x + rect.width / 2, rect.y + rect.height / 2, "centre");
    if (primary) {
      const r = primary.getBoundingClientRect();
      probe(r.left + r.width / 2, r.top + r.height / 2, "primary action");
    }
    checks.push({
      name: "not-covered",
      ok: hits.length === 0,
      detail:
        hits.length > 0
          ? hits.join("; ")
          : stacked.length > 0
            ? `below another decision window — ${stacked.join("; ")}`
            : "topmost at its centre and at its primary action",
    });

    /* Text: font size and clipping. */
    const tiny: string[] = [];
    const clipped: string[] = [];
    const elements = [root, ...Array.from(root.querySelectorAll("*"))];
    for (const el of elements) {
      if (!(el instanceof HTMLElement) && !(el instanceof SVGElement)) continue;
      if (!visible(el)) continue;
      const style = getComputedStyle(el);
      if (style.display === "inline") continue;
      const hasOwnText = Array.from(el.childNodes).some(
        (node) => node.nodeType === Node.TEXT_NODE && (node.textContent ?? "").trim().length > 0,
      );
      const size = Number.parseFloat(style.fontSize);
      if (hasOwnText && Number.isFinite(size) && size > 0 && size < arg.minFontPx) {
        tiny.push(`${size}px: "${text(el).slice(0, 32)}"`);
      }
      const clipX =
        hasOwnText &&
        (style.overflowX === "hidden" || style.overflowX === "clip") &&
        el.scrollWidth > el.clientWidth + 2;
      const clipY =
        hasOwnText &&
        (style.overflowY === "hidden" || style.overflowY === "clip") &&
        el.scrollHeight > el.clientHeight + 2;
      if (clipX || clipY) {
        const what = clipX ? "width" : "height";
        clipped.push(
          `${what}: "${text(el).slice(0, 32)}" (${el.scrollWidth}x${el.scrollHeight} in ${el.clientWidth}x${el.clientHeight})`,
        );
      }
    }
    checks.push({
      name: "no-tiny-font",
      ok: tiny.length === 0,
      detail: tiny.length === 0 ? `every text >= ${arg.minFontPx}px` : tiny.slice(0, 5).join("; "),
    });
    checks.push({
      name: "no-clipped-text",
      ok: clipped.length === 0,
      detail: clipped.length === 0 ? "nothing clipped" : clipped.slice(0, 5).join("; "),
    });

    /* T-0443 `no-clipped-button` facts: for every enabled button/action, its full rect against
       the box left by the real clipping ancestors (viewport ∩ ancestors up to the window whose
       overflow clips), plus per-axis revealability: only the ancestor that actually clips the
       cut edge (the binding clipper for that edge) counts, only on that axis, and only if
       scrolling it can bring the button fully into its own box — a `position: sticky` chain
       between button and clipper (e.g. the status panel's sticky finish bar) never moves.
       Judged in Node (`finalizeReport`). */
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
    const buttons: ButtonClipFact[] = Array.from(
      root.querySelectorAll(
        "button, [role='button'], a[href], input[type='button'], input[type='submit']",
      ),
    )
      .filter((el) => visible(el) && !disabled(el))
      .map((el) => {
        const buttonRect = rectOf(el);
        /* The chain from the button up to the window, and the ancestors that actually clip. */
        const chain: Element[] = [el];
        let ancestor: Element | null = el.parentElement;
        while (ancestor !== null) {
          chain.push(ancestor);
          if (ancestor === root) break;
          ancestor = ancestor.parentElement;
        }
        type Clipper = {
          el: Element;
          rect: RectLike;
          overflowX: string;
          overflowY: string;
        };
        const clippers: Clipper[] = [];
        let clipRect: RectLike = { x: 0, y: 0, width: vw, height: vh };
        for (const anc of chain.slice(1)) {
          const style = getComputedStyle(anc);
          if (style.overflowX === "visible" && style.overflowY === "visible") continue;
          const ancRect = rectOf(anc);
          clippers.push({ el: anc, rect: ancRect, overflowX: style.overflowX, overflowY: style.overflowY });
          clipRect = intersectRects(clipRect, ancRect);
        }
        /* Can scrolling `clipper` on `axis` bring the button fully inside the clipper's box? */
        const revealableBy = (clipper: Clipper, axis: "x" | "y"): boolean => {
          const overflow = axis === "x" ? clipper.overflowX : clipper.overflowY;
          if (overflow !== "auto" && overflow !== "scroll") return false;
          const anc = clipper.el as HTMLElement;
          const horizontal = axis === "x";
          const scrollMax = horizontal
            ? anc.scrollWidth - anc.clientWidth
            : anc.scrollHeight - anc.clientHeight;
          if (scrollMax <= EPS) return false;
          /* A sticky element between the button and the clipper does not move when it scrolls. */
          const clipperIndex = chain.indexOf(clipper.el);
          for (let i = 0; i < clipperIndex; i += 1) {
            if (getComputedStyle(chain[i]).position === "sticky") return false;
          }
          const offsetInContent = horizontal
            ? buttonRect.x - clipper.rect.x + anc.scrollLeft
            : buttonRect.y - clipper.rect.y + anc.scrollTop;
          const size = horizontal ? buttonRect.width : buttonRect.height;
          const visibleSize = horizontal ? anc.clientWidth : anc.clientHeight;
          const lowestScroll = Math.max(0, offsetInContent + size - visibleSize);
          const highestScroll = Math.min(scrollMax, offsetInContent);
          return lowestScroll <= highestScroll + EPS;
        };
        /* The binding clipper for one edge: the outermost clipping ancestor whose edge is the
           clip box's edge (the walk goes innermost → outermost, so the last match wins). */
        const bindingClipper = (
          axis: "x" | "y",
          edge: "min" | "max",
        ): Clipper | null => {
          const axisOverflow = (c: Clipper) => (axis === "x" ? c.overflowX : c.overflowY);
          const clipEdge =
            axis === "x"
              ? edge === "min"
                ? clipRect.x
                : clipRect.x + clipRect.width
              : edge === "min"
                ? clipRect.y
                : clipRect.y + clipRect.height;
          let binding: Clipper | null = null;
          for (const clipper of clippers) {
            if (axisOverflow(clipper) === "visible") continue;
            const clipperEdge =
              axis === "x"
                ? edge === "min"
                  ? clipper.rect.x
                  : clipper.rect.x + clipper.rect.width
                : edge === "min"
                  ? clipper.rect.y
                  : clipper.rect.y + clipper.rect.height;
            if (Math.abs(clipperEdge - clipEdge) <= EPS) binding = clipper;
          }
          return binding;
        };
        const axisRevealable = (axis: "x" | "y"): boolean => {
          const cutMin =
            axis === "x"
              ? buttonRect.x < clipRect.x - EPS
              : buttonRect.y < clipRect.y - EPS;
          const cutMax =
            axis === "x"
              ? buttonRect.x + buttonRect.width > clipRect.x + clipRect.width + EPS
              : buttonRect.y + buttonRect.height > clipRect.y + clipRect.height + EPS;
          /* Both binding clippers (when both edges are cut) must be able to reveal it. */
          const edges: ("min" | "max")[] = [
            ...(cutMin ? ["min" as const] : []),
            ...(cutMax ? ["max" as const] : []),
          ];
          return edges.every((edge) => {
            const clipper = bindingClipper(axis, edge);
            return clipper !== null && revealableBy(clipper, axis);
          });
        };
        return {
          label: (el.getAttribute("aria-label") ?? text(el)).trim().slice(0, 60),
          buttonRect,
          clipRect,
          revealableX: axisRevealable("x"),
          revealableY: axisRevealable("y"),
        };
      });

    /* T-0523 `centred` fact: the panel that must sit in the free area's centre, or `null`
       for windows docked on purpose (strategy `.topDock`, Decisions column, banners).
       - a `[data-fullscreen-overlay]`: its first visible dialog child when it wraps one,
         else its single visible content child (the centred panel of e.g. Exploration,
         whose overlay root is the full-viewport grid), else the scene root itself (a
         full scene fills the axes and passes by the fills rule);
       - a centred (non-floating) AppModal/ds dialog: a `data-ds-window` popup that is not
         floating and whose parent is the ds modal inner (fixed, viewport-sized). The
         parent test is what keeps the docked strategy `.topDock` out: it also carries
         `data-ds-window`, but it is a plain div in the game shell, not a ds popup. */
    let centred: CentredFact | null = null;
    if (root.matches("[data-fullscreen-overlay]")) {
      const dialogChild =
        Array.from(root.querySelectorAll("[role='dialog']")).find(
          (el) => el !== root && visible(el),
        ) ?? null;
      const contentChildren = Array.from(root.children).filter(
        (el) => visible(el) && el.getAttribute("aria-hidden") !== "true",
      );
      const panelEl = dialogChild ?? (contentChildren.length === 1 ? contentChildren[0] : root);
      centred = { kind: "fullscreen-overlay", panel: rectOf(panelEl) };
    } else if (
      root.hasAttribute("data-ds-window") &&
      !root.hasAttribute("data-floating") &&
      !root.hasAttribute("data-dock-side") &&
      !Array.from(root.classList).some((token) => token.includes("topDock"))
    ) {
      const parent = root.parentElement;
      if (parent !== null) {
        const parentStyle = getComputedStyle(parent);
        const parentRect = parent.getBoundingClientRect();
        if (
          parentStyle.position === "fixed" &&
          parentRect.width >= vw - EPS &&
          parentRect.height >= vh - EPS
        ) {
          centred = { kind: "centred-modal", panel: rect };
        }
      }
    }

    return {
      label: name,
      role: root.getAttribute("role"),
      marker,
      rect,
      checks,
      facts: {
        isDecisionDialog: root.matches(DIALOG_JOINED),
        isFullscreenOverlay: root.matches("[data-fullscreen-overlay]"),
        stackedCandidates,
        buttons,
        centred,
      },
    };
  });

  /* T-0443 `banner-top-slot` facts, collected page-wide: a banner may be nested inside a
     full-screen window (the council status row), so the outermost-roots filter above would
     drop it. `--map-viewport-top` is measured with a probe element whose computed `top`
     resolves the `calc()` to px. */
  /* No `0px` fallback: an undefined `--map-viewport-top` invalidates the declaration and the
     computed `top` is `auto`, which the Node-side parser turns into "could not resolve". */
  const viewportTopCss: string | null = (() => {
    const probeEl = document.createElement("div");
    probeEl.style.cssText = "position:absolute;visibility:hidden;top:var(--map-viewport-top)";
    document.documentElement.appendChild(probeEl);
    const resolved = getComputedStyle(probeEl).top;
    probeEl.remove();
    return resolved;
  })();
  /* T-0523: `--banner-slot-h` with the same `0px` fallback `AppModal` uses, so an unset
     variable (no open banner slot) resolves to 0 instead of `auto`. */
  const bannerSlotCss: string | null = (() => {
    const probeEl = document.createElement("div");
    probeEl.style.cssText = "position:absolute;visibility:hidden;top:var(--banner-slot-h, 0px)";
    document.documentElement.appendChild(probeEl);
    const resolved = getComputedStyle(probeEl).top;
    probeEl.remove();
    return resolved;
  })();

  const banners: BannerFact[] = Array.from(document.querySelectorAll("[data-reaction-banner]"))
    .filter(visible)
    .map((banner) => {
      const rect = banner.getBoundingClientRect();
      const coveringHits: string[] = [];
      const probeBanner = (x: number, y: number, where: string) => {
        if (x < 0 || y < 0 || x > vw - 1 || y > vh - 1) return;
        const hit = document.elementFromPoint(x, y);
        if (hit === null || hit === banner || banner.contains(hit)) return;
        const covering = hit.closest(JOINED);
        const label = covering
          ? accessibleName(covering) || text(covering).slice(0, 40)
          : text(hit).slice(0, 40);
        coveringHits.push(`${where}: ${hit.tagName.toLowerCase()}${label ? ` "${label}"` : ""}`);
      };
      probeBanner(rect.left + rect.width / 2, rect.top + rect.height / 2, "centre");
      for (const el of Array.from(banner.querySelectorAll("button")).filter(
        (btn) => visible(btn) && !disabled(btn),
      )) {
        const r = el.getBoundingClientRect();
        const btnLabel = (el.getAttribute("aria-label") ?? text(el)).trim().slice(0, 40);
        probeBanner(r.left + r.width / 2, r.top + r.height / 2, `button "${btnLabel}"`);
      }
      return {
        label: accessibleName(banner) || text(banner).slice(0, 40),
        top: rect.top,
        inRow: banner.hasAttribute("data-in-row"),
        coveringHits,
      };
    });

  /* T-0668 layout facts, page-wide: row misalignment (flex/grid rows' children), side insets
     (buttons, chips, notices, dialog headers) and full-width band candidates. Judged in Node
     (`finalizeReport`/`layoutWarnings`); never a failure, written to the sidecar as warnings. */
  const describe = (el: Element): string => {
    const aria = (el.getAttribute("aria-label") ?? "").trim();
    if (aria) return `${el.tagName.toLowerCase()} "${aria.slice(0, 40)}"`;
    const snippet = text(el).slice(0, 40);
    const rawClass = (el as HTMLElement).className;
    const cls = typeof rawClass === "string" ? (rawClass.split(/\s+/)[0] ?? "") : "";
    return `${el.tagName.toLowerCase()}${cls ? `.${cls}` : ""}${snippet ? ` "${snippet}"` : ""}`;
  };

  /* Row facts: one read-only pass over flex/grid rows (HTML elements with >= 2 visible
     children). Boxes are the direct children's own rects. Only real single-line rows of
     inline content count: a wrapping flex row is skipped, a multi-row grid is split into its
     visual lines (children whose boxes share vertical overlap), and each child is flagged when
     it is a page region, a block container holding other rows, or an empty box. Baselines are
     only needed for rows that are not align-items:center; they are measured afterwards in
     batched write/read/restore phases so the sweep triggers O(1) reflows, not one per item
     (the game page is huge). */
  const PHRASING_TAGS = new Set([
    "span", "b", "strong", "i", "em", "small", "svg", "img", "br", "code", "kbd", "mark",
    "sub", "sup", "abbr", "time",
  ]);
  const REGION_ROLES = new Set([
    "main", "complementary", "region", "navigation", "banner", "contentinfo", "form", "list",
    "listitem", "listbox", "dialog", "menu", "toolbar",
  ]);
  const CONTROL_SELECTOR =
    "button, [role='button'], [class*='chip' i], [class*='badge' i], svg, img, canvas, input, select, textarea";
  const MEDIA_SELECTOR = "svg, img, canvas, input, select, textarea, button";
  const itemFlags = (child: Element): { region: boolean; container: boolean; empty: boolean } => {
    const role = (child.getAttribute("role") ?? "").toLowerCase();
    const isControl = child.matches(CONTROL_SELECTOR);
    const leaf =
      isControl ||
      Array.from(child.querySelectorAll("*")).every((d) => PHRASING_TAGS.has(d.tagName.toLowerCase()));
    const hasMedia =
      child.matches(MEDIA_SELECTOR) || child.querySelector(MEDIA_SELECTOR) !== null;
    return {
      region: REGION_ROLES.has(role),
      container: !leaf,
      empty: text(child).length === 0 && !hasMedia && !isControl,
    };
  };
  const rows: RowFact[] = [];
  const baselineJobs: { child: Element; target: RowItemFact }[] = [];
  for (const row of Array.from(document.querySelectorAll("*"))) {
    if (!(row instanceof HTMLElement) || row.children.length < 2) continue;
    if (!visible(row)) continue;
    const style = getComputedStyle(row);
    const display = style.display;
    const isGrid = display === "grid" || display === "inline-grid";
    const flexOrGrid =
      display === "flex" || display === "inline-flex" || isGrid;
    if (!flexOrGrid || style.flexDirection !== "row") continue;
    const children = Array.from(row.children).filter(visible);
    if (children.length < 2) continue;
    const alignCenter = style.alignItems === "center";
    const located = children
      .map((child) => ({ child, box: rectOf(child) }))
      .sort((a, b) => a.box.y - b.box.y || a.box.x - b.box.x);
    const lines: (typeof located)[] = [];
    if (isGrid) {
      /* Grid rows: group by the item's top edge (tolerance 8px), so an item spanning two rows
         (the scene header icon with `grid-row: span 2`) stays on the first line and is never
         put on the row-2 line with the small text below it. */
      const GRID_ROW_TOP_TOLERANCE = 8;
      for (const entry of located) {
        const current = lines[lines.length - 1];
        const lineTop = current?.[0]?.box.y;
        if (
          current === undefined ||
          lineTop === undefined ||
          entry.box.y - lineTop > GRID_ROW_TOP_TOLERANCE
        ) {
          lines.push([entry]);
        } else {
          current.push(entry);
        }
      }
    } else {
      let lineBottom = -Infinity;
      for (const entry of located) {
        const current = lines[lines.length - 1];
        if (current === undefined || entry.box.y >= lineBottom - 0.5) {
          lines.push([entry]);
          lineBottom = entry.box.y + entry.box.height;
        } else {
          current.push(entry);
          lineBottom = Math.max(lineBottom, entry.box.y + entry.box.height);
        }
      }
      /* A wrapping flex container is not one row: skip it entirely. */
      if (lines.length > 1) continue;
    }
    for (const line of lines) {
      if (line.length < 2) continue;
      const items: RowItemFact[] = line.map(({ child, box }) => ({
        label: describe(child),
        box,
        baseline: alignCenter ? box.y + box.height / 2 : box.y + box.height,
        ...itemFlags(child),
      }));
      if (!alignCenter) {
        line.forEach(({ child }, index) => {
          const target = items[index];
          if (target !== undefined) baselineJobs.push({ child, target });
        });
      }
      rows.push({ label: describe(row), alignCenter, items });
    }
  }
  const pendingBaselines: {
    host: Node;
    node: Node;
    wrapper: HTMLElement;
    probe: HTMLElement;
    target: RowItemFact;
  }[] = [];
  for (const job of baselineJobs) {
    const walker = document.createTreeWalker(job.child, NodeFilter.SHOW_TEXT);
    let node: Node | null = walker.nextNode();
    while (node !== null && (node.textContent ?? "").trim().length === 0) node = walker.nextNode();
    const host = node?.parentNode ?? null;
    if (node === null || host === null) continue;
    const wrapper = document.createElement("span");
    wrapper.style.cssText = "display:inline;";
    const probe = document.createElement("span");
    probe.style.cssText =
      "display:inline-block;width:0;height:0;padding:0;margin:0;border:0;vertical-align:baseline;";
    wrapper.appendChild(probe);
    try {
      host.insertBefore(wrapper, node);
      wrapper.appendChild(node);
      pendingBaselines.push({ host, node, wrapper, probe, target: job.target });
    } catch {
      try {
        wrapper.remove();
      } catch {
        /* detached */
      }
    }
  }
  for (const pending of pendingBaselines) {
    try {
      const r = pending.probe.getBoundingClientRect();
      if (Number.isFinite(r.bottom) && Number.isFinite(r.top)) pending.target.baseline = r.bottom;
    } catch {
      /* keep fallback */
    }
  }
  // Restore nested grid/control probes inside out, as in the shell gallery.
  for (const pending of pendingBaselines.reverse()) {
    try {
      pending.host.insertBefore(pending.node, pending.wrapper);
      pending.wrapper.remove();
    } catch {
      /* DOM changed under us */
    }
  }

  const sideInsets: SideInsetFact[] = [];
  const INSET_SELECTOR = [
    "button",
    "[role='button']",
    "[class*='chip' i]",
    "[role='status']",
    "[role='alert']",
    "[class*='notice' i]",
    "[role='dialog'] [class*='header' i]",
    "[data-ds-window] [class*='header' i]",
  ].join(",");
  const closeSelector =
    "[aria-label*='close' i], [aria-label*='dismiss' i], [title*='close' i], [title*='dismiss' i], [data-close]";
  const hasCloseControl = (el: Element): boolean =>
    Array.from(el.querySelectorAll(closeSelector)).some(visible);
  const hasIconChild = (el: Element): boolean =>
    Array.from(el.children).some(
      (child) => child.matches("svg, img") || child.querySelector("svg, img") !== null,
    );
  const hasAbsoluteChild = (el: Element): boolean =>
    Array.from(el.children).some((child) => {
      const position = getComputedStyle(child).position;
      return position === "absolute" || position === "fixed";
    });
  const isDiscOrIcon = (child: Element): boolean => {
    if (child.matches("svg, img") || child.querySelector("svg, img") !== null) return true;
    const rect = rectOf(child);
    if (rect.width < 1 || rect.height < 1) return false;
    const rawClass = (child as HTMLElement).className;
    if (
      typeof rawClass === "string" &&
      /(disc|dot|orb|circle|zero|badge|icon)/i.test(rawClass)
    ) {
      return true;
    }
    const cs = getComputedStyle(child);
    const minSide = Math.min(rect.width, rect.height);
    if (minSide > 24) return false;
    const radii = [
      cs.borderTopLeftRadius,
      cs.borderTopRightRadius,
      cs.borderBottomLeftRadius,
      cs.borderBottomRightRadius,
    ];
    return radii.every((raw) => {
      const value = raw.trim();
      if (value.endsWith("%")) return Number.parseFloat(value) >= 50;
      const px = Number.parseFloat(value);
      return Number.isFinite(px) && px >= minSide / 2 - 0.5;
    });
  };
  const seenInset = new Set<Element>();
  for (const el of Array.from(document.querySelectorAll(INSET_SELECTOR))) {
    if (seenInset.has(el) || !visible(el)) continue;
    seenInset.add(el);
    const style = getComputedStyle(el);
    const px = (value: string): number => {
      const n = Number.parseFloat(value);
      return Number.isFinite(n) ? n : 0;
    };
    const display = style.display;
    const first = el.firstElementChild;
    const last = el.lastElementChild;
    sideInsets.push({
      label: describe(el),
      leftInset: px(style.borderLeftWidth) + px(style.paddingLeft),
      rightInset: px(style.borderRightWidth) + px(style.paddingRight),
      exempt: hasCloseControl(el),
      isFlexOrGrid:
        display === "flex" ||
        display === "inline-flex" ||
        display === "grid" ||
        display === "inline-grid",
      hasIconChild: hasIconChild(el),
      hasAbsoluteChild: hasAbsoluteChild(el),
      firstChildIsDiscIcon: first !== null && isDiscOrIcon(first),
      lastChildIsDiscIcon: last !== null && isDiscOrIcon(last),
    });
  }

  /* Full-width band candidates: explicit `data-audit-band`, or a static/relative block
     role=status/alert child of a fixed/absolute layer that spans the viewport width. */
  const bands: BandFact[] = [];
  for (const el of Array.from(
    document.querySelectorAll("[data-audit-band], [role='status'], [role='alert']"),
  )) {
    if (!visible(el)) continue;
    if (!el.hasAttribute("data-audit-band")) {
      const st = getComputedStyle(el);
      if (st.position !== "static" && st.position !== "relative") continue;
      if (st.display.startsWith("inline")) continue;
      const parent = el.parentElement;
      if (parent === null) continue;
      const pst = getComputedStyle(parent);
      if (pst.position !== "fixed" && pst.position !== "absolute") continue;
      if (parent.getBoundingClientRect().width < vw * 0.95) continue;
    }
    bands.push({ label: describe(el), width: rectOf(el).width });
  }

  return {
    viewport: { width: vw, height: vh },
    candidates: roots.length,
    windows,
    expectedSeen,
    banners,
    viewportTopCss,
    bannerSlotCss,
    rows,
    sideInsets,
    bands,
  };
}

/* ---------------------------------------------------------------- expected surface ------------- */

/**
 * The marker a key's PRIMARY surface must show, mirroring `_primary_surface` in
 * `tests/engine/fuzz.py`. `null` = the surface has no single stable root marker (a family of
 * panels), so only the presence of a decision window is asserted.
 */
function markerFor(segment: string): Marker | null {
  const [field, value = ""] = segment.split("=");
  switch (field) {
    case "setup":
      return { selector: "[role='dialog'][aria-label='Game setup']", text: null };
    case "heldPlay":
      return { selector: reactionBannerMarker("Sabotage window"), text: null };
    case "reactionPause":
      return { selector: reactionBannerMarker("Reaction window"), text: null };
    case "activeCombat":
      return { selector: "[data-fullscreen-overlay][aria-label*='combat:']", text: null };
    case "activeInvasion":
      return { selector: "[data-fullscreen-overlay][aria-label^='Invasion of ']", text: null };
    case "activeExploration":
      return { selector: "[data-fullscreen-overlay][aria-label^='Exploration of ']", text: null };
    case "productionGrant":
    case "tacticalStep":
      // T-0641: production mounts the action-panel frame: a granted production is the
      // "Production in ..." aside, tactical production lives inside the "Tactical action"
      // panel; both carry data-production while production is taking input.
      return {
        selector:
          "[data-production][aria-label^='Production in '], [data-production][aria-label='Tactical action']",
        text: null,
      };
    case "status":
      return { selector: "[data-phase-window][aria-label='Status phase']", text: null };
    case "agendaPhase":
      return { selector: "[role='dialog'][aria-label^='Galactic Council']", text: null };
    case "thundersEdge":
      return {
        selector:
          "[role='dialog'][aria-label='Ingress tokens'], [role='dialog'][aria-label=\"Thunder's Edge\"]",
        text: null,
      };
    case "transactionTables":
      return { selector: "[data-decision-zone][aria-label^='Trading table']", text: null };
    case "phase":
      return { selector: "[aria-label='Strategy Cards on the table']", text: null };
    case "pendingStrategy":
      return { selector: "[data-phase-window], [role='dialog']", text: null };
    case "pendingWindow":
      switch (value) {
        case "STRATEGY_SECONDARY":
          return { selector: "[role='dialog']", text: "secondary" };
        case "CAPACITY":
          return { selector: "[role='dialog']", text: "capacity" };
        case "FLEET_POOL":
          return { selector: "[role='dialog']", text: "fleet pool" };
        case "SPACE_CANNON":
          return {
            selector:
              "[role='dialog'], [data-fullscreen-overlay], [data-decision-zone], [aria-label='Tactical action'], [aria-label='Space Cannon response']",
            text: "space cannon",
          };
        case "COMBAT_ASSIGN_HITS":
        case "COMBAT_RETREAT":
          return { selector: "[data-fullscreen-overlay][aria-label*='combat:']", text: null };
        default:
          return null; // REACTION: a timing-window panel with no root marker of its own
      }
    case "pendingOffers":
      return null; // offer classes render inside the Decisions column or the research window
    default:
      return null;
  }
}

/** `_primary_surface` priority order from tests/engine/fuzz.py, used to pick the primary segment. */
const PRIORITY = [
  "setup",
  "heldPlay",
  "reactionPause",
  "productionGrant",
  "pendingWindow",
  "pendingOffers",
  "activeCombat",
  "activeExploration",
  "activeInvasion",
  "pendingStrategy",
  "tacticalStep",
  "status",
  "agendaPhase",
  "thundersEdge",
  "transactionTables",
  "phase",
];

function primarySegment(key: string): string | null {
  const segments = key.split("|");
  for (const field of PRIORITY) {
    const found = segments.find((segment) => segment.split("=")[0] === field);
    if (found) return found;
  }
  return segments[0] ?? null;
}

/* ---------------------------------------------------------------- catalogue ------------------- */

/**
 * Every decision kind the frontend can render, as far as the web-data discriminator is closed.
 * Mirrors `tests/engine/fuzz.py::WINDOW_SURFACES` and the values of the core enums
 * (`src/core/game_state.py`) plus the offer branches of `domains/offers/OffersModal.tsx`.
 * `closed: false` = an open set (card-specific steps), so "never seen" is not claimed.
 */
const CATALOGUE: { group: string; values: string[]; closed: boolean; note?: string }[] = [
  {
    group: "WINDOW_SURFACES (fuzz)",
    closed: true,
    values: [
      "setup", "heldPlay", "reactionPause", "pendingWindow", "activeCombat", "activeInvasion",
      "activeExploration", "productionGrant", "tacticalStep", "pendingStrategy", "pendingOffers",
      "status", "agendaPhase", "thundersEdge", "transactionTables", "phase",
    ],
  },
  { group: "setup (SetupStage)", closed: true, values: ["SECRETS", "CUSTODIANS", "OBJECTIVES"] },
  {
    group: "pendingWindow (WindowType)",
    closed: true,
    values: [
      "STRATEGY_SECONDARY", "COMBAT_ASSIGN_HITS", "COMBAT_RETREAT", "CAPACITY", "FLEET_POOL",
      "SPACE_CANNON", "REACTION",
    ],
  },
  {
    group: "activeCombat (kind.step)",
    closed: true,
    values: [
      "space.AFB", "space.ROLL", "space.RETREAT", "space.DONE",
      "ground.AFB", "ground.ROLL", "ground.RETREAT", "ground.DONE",
    ],
    note: "AFB/RETREAT are space-only in the rules; the pairs list the dispatcher's inputs",
  },
  {
    group: "activeInvasion (InvasionPhase)",
    closed: true,
    values: [
      "BOMBARDMENT", "COMMIT", "SPACE_CANNON_DEFENSE", "GROUND_COMBAT", "ESTABLISH",
    ],
  },
  {
    group: "agendaPhase (AgendaStep)",
    closed: true,
    values: ["REVEAL", "VOTE", "TIEBREAK", "COUNTED", "RESOLVED", "COMPLETE"],
  },
  {
    group: "status (StatusStep)",
    closed: true,
    values: ["SCORE_OBJECTIVES", "REDISTRIBUTE", "COMPLETE"],
  },
  {
    group: "pendingOffers (offer class)",
    closed: true,
    values: ["generic", "research", "deal", "pools", "hyperlane"],
  },
  { group: "thundersEdge", closed: true, values: ["ingress", "placement"] },
  { group: "phase", closed: true, values: ["strategy"] },
  {
    group: "pendingStrategy (primary step)",
    closed: false,
    values: [
      "agenda_order", "choose_free_players", "choose_speaker", "choose_system", "distribute",
      "ready_planets", "research", "research_paid", "score_and_draw", "spend_influence",
    ],
    note: "step ids are card-specific; the list is what earlier runs reached, not a closed set",
  },
];

/** The values a key shows for one surface (the key format is `field=value` segments). */
function valuesOf(key: string, field: string): string[] {
  const found: string[] = [];
  for (const segment of key.split("|")) {
    const [name, value] = segment.split("=");
    if (name === field && value !== undefined) found.push(value);
  }
  return found;
}

function seenForGroup(key: string, group: string): string[] {
  const field = group.split(" ")[0] ?? "";
  if (field === "WINDOW_SURFACES") {
    return key.split("|").map((segment) => segment.split("=")[0] ?? "");
  }
  if (field === "pendingOffers") {
    // `pendingOffers=generic+research`: one key can carry several classes.
    return valuesOf(key, field).flatMap((value) => value.split("+"));
  }
  return valuesOf(key, field);
}

/* ---------------------------------------------------------------- the run --------------------- */

const collected = collectSnapshots();
const only = (process.env.AUDIT_ONLY ?? "")
  .split(",")
  .map((token) => token.trim())
  .filter(Boolean);
/** T-0709: one ISO start-time id per sweep process, stamped into every sidecar and catalogue. */
const RUN_ID = new Date().toISOString();
const snapshots = collected.snapshots.filter(
  (snap) => only.length === 0 || only.some((token) => snap.key.includes(token) || snap.file.includes(token)),
);

const counters = { snapshots: 0, loaded: 0, screenshots: 0, windows: 0, failedChecks: 0 };

function shotName(snapshot: Snapshot): string {
  return snapshot.file.replace(/\.db$/i, "");
}

/**
 * T-0455: a snapshot whose board state matters (heavy command-token pools) also opens the
 * Player tab, because the command sheet lives there and the map tab never shows it. The
 * desk player is the turn player, which is the heavy-token seat in that scenario.
 */
const HEAVY_TOKENS_SUFFIX = "board=heavy-tokens";

async function openPlayerBoard(page: Page): Promise<void> {
  await page.getByRole("tab", { name: "Player", exact: true }).click();
  // Not merely "a Command sheet exists": tabs are keepMounted, so the sheet's DOM
  // can be present while its panel is hidden. Wait until the Player tab is the
  // selected one AND the sheet is actually laid out (visible box, shown styles).
  await page
    .waitForFunction(
      () => {
        const tab = document.querySelector("[role='tab'][aria-selected='true']");
        if ((tab?.textContent ?? "").trim() !== "Player") return false;
        const sheet = document.querySelector("[aria-label='Command sheet']");
        if (sheet === null) return false;
        const rect = sheet.getBoundingClientRect();
        const style = getComputedStyle(sheet);
        return (
          rect.width > 1 &&
          rect.height > 1 &&
          style.display !== "none" &&
          style.visibility !== "hidden"
        );
      },
      null,
      { timeout: 20_000 },
    )
    .catch(() => undefined);
  // At the narrower sweep size the sheet sits below the fold of the single-column
  // board; bring it into the shot (a no-op at 1920, where it is already visible).
  await page
    .locator("[aria-label='Command sheet']")
    .first()
    .scrollIntoViewIfNeeded()
    .catch(() => undefined);
}

function writeJson(file: string, value: unknown): void {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, `${JSON.stringify(value, null, 2)}\n`, "utf8");
}

/**
 * T-0668 attempt 3: PhaseSweep's band lives 1.6s after a phase change, which an at-rest save
 * load never triggers. To prove the banner-width collector actually sees `[data-audit-band]`
 * (sidecar `band_count > 0`), one designated shot mounts a full-width fixture with the same
 * attribute (it passes the 95% width rule, so it adds no warning) and removes it before the
 * screenshot.
 */
function mountBandFixture(): void {
  const fixture = document.createElement("div");
  fixture.id = "audit-band-fixture";
  fixture.setAttribute("data-audit-band", "");
  fixture.setAttribute("data-audit-fixture-band", "");
  fixture.setAttribute("aria-hidden", "true");
  fixture.style.cssText = `position:fixed;left:0;top:0;width:${window.innerWidth}px;height:2px;pointer-events:none;background:transparent;z-index:-1;`;
  document.body.appendChild(fixture);
}

function removeBandFixture(): void {
  document.getElementById("audit-band-fixture")?.remove();
}

/**
 * The T-0523 free area: horizontally the viewport; vertically from
 * `max(--map-viewport-top, --banner-slot-h)` (banner slot 0 when unset) to the bottom.
 * `null` when `--map-viewport-top` cannot be resolved.
 */
function centredFreeRect(report: PageInspection): RectLike | null {
  const viewportTopPx = parseViewportTopPx(report.viewportTopCss);
  if (viewportTopPx === null) return null;
  const bannerSlotPx = parseViewportTopPx(report.bannerSlotCss) ?? 0;
  const top = Math.max(viewportTopPx, bannerSlotPx);
  return {
    x: 0,
    y: top,
    width: report.viewport.width,
    height: Math.max(0, report.viewport.height - top),
  };
}

/**
 * Judges the T-0443 facts `inspectWindows` collected in the browser, appending the `stacked`,
 * `no-clipped-button` and (T-0523) `centred` checks to each window (`banner-top-slot` is a
 * page-level check, added in `verdict`). Runs in Node on every fresh report from
 * `page.evaluate`, so each report is judged exactly once.
 */
function finalizeReport(report: PageInspection): PageInspection {
  const viewportRect: RectLike = { x: 0, y: 0, width: report.viewport.width, height: report.viewport.height };
  const freeRect = centredFreeRect(report);
  for (const window of report.windows) {
    const facts = window.facts;
    if (!facts) continue;
    const stacked = evaluateStacked(
      facts.stackedCandidates,
      { isDecisionDialog: facts.isDecisionDialog, isFullscreenOverlay: facts.isFullscreenOverlay },
      viewportRect,
    );
    window.checks.push({ name: "stacked", ok: stacked.ok, detail: stacked.detail });
    const clippedButtons = evaluateClippedButtons(facts.buttons);
    window.checks.push({
      name: "no-clipped-button",
      ok: clippedButtons.ok,
      detail: clippedButtons.detail,
    });
    if (facts.centred) {
      if (freeRect === null) {
        window.checks.push({
          name: "centred",
          ok: false,
          detail: `${facts.centred.kind}: could not resolve --map-viewport-top for the free area`,
        });
      } else {
        const verdictForPanel = evaluateCentred(facts.centred.panel, freeRect);
        window.checks.push({
          name: "centred",
          ok: verdictForPanel.ok,
          detail: `${facts.centred.kind}: dx ${Math.round(verdictForPanel.dx)}px dy ${Math.round(verdictForPanel.dy)}px (panel ${Math.round(facts.centred.panel.width)}x${Math.round(facts.centred.panel.height)} vs free area ${Math.round(freeRect.width)}x${Math.round(freeRect.height)} from y ${Math.round(freeRect.y)}px)`,
          dx: Math.round(verdictForPanel.dx),
          dy: Math.round(verdictForPanel.dy),
        });
      }
    }
  }
  return report;
}

/** Waits until the visible decision windows stop moving (layout settled) or the timeout passes. */
async function settle(page: Page, marker: Marker | null, timeoutMs = 12_000): Promise<PageInspection> {
  const deadline = Date.now() + timeoutMs;
  let previous = "";
  let stable = 0;
  let report = finalizeReport(await page.evaluate(inspectWindows, { minFontPx: MIN_FONT_PX, marker }));
  while (Date.now() < deadline) {
    const current = report.windows
      .map(
        (window) =>
          `${window.marker}@${Math.round(window.rect.x)},${Math.round(window.rect.y)},${Math.round(window.rect.width)}x${Math.round(window.rect.height)}`,
      )
      .sort()
      .join("|");
    if (current === previous && current !== "") {
      stable += 1;
      if (stable >= 2) return report;
    } else {
      stable = 0;
      previous = current;
    }
    await page.waitForTimeout(250);
    report = finalizeReport(await page.evaluate(inspectWindows, { minFontPx: MIN_FONT_PX, marker }));
  }
  return report;
}

/**
 * T-0668 warnings: row misalignment, side insets and part-width banners, judged in Node from
 * the page-wide facts `inspectWindows` collected. Written to the sidecar as `warnings`; never
 * part of the pass/fail checks (they are the surface passes' to-do list, not run failures).
 */
function layoutWarnings(report: PageInspection): LayoutFinding[] {
  return [
    ...evaluateRowAlignment(report.rows ?? []),
    ...evaluateSideInsets(report.sideInsets ?? []),
    ...evaluateBannerWidths(report.bands ?? [], report.viewport.width),
  ];
}

/**
 * The per-size verdict: the screen has a decision window, it is the expected one when the key names
 * a surface with a stable marker, and every window check passed.
 */
function verdict(
  report: PageInspection,
  expected: string | null,
  marker: Marker | null,
): WindowCheck[] {
  const checks: WindowCheck[] = [];
  checks.push({
    name: "window-present",
    ok: report.windows.length > 0,
    detail:
      report.windows.length === 0
        ? "no decision window in the DOM"
        : `${report.windows.length} window(s)`,
  });
  if (marker !== null) {
    const described = `${marker.selector}${marker.text ? ` containing "${marker.text}"` : ""}`;
    checks.push({
      name: "expected-surface",
      ok: report.expectedSeen === true,
      detail: `${expected ?? "?"} → ${described}`,
    });
  }
  for (const banner of report.banners ?? []) {
    const verdictForBanner = evaluateBannerTopSlot({
      top: banner.top,
      viewportTopPx: parseViewportTopPx(report.viewportTopCss),
      inRow: banner.inRow,
      coveringHits: banner.coveringHits,
    });
    checks.push({
      name: "banner-top-slot",
      ok: verdictForBanner.ok,
      detail: `${banner.label || "(banner)"}: ${verdictForBanner.detail}`,
    });
  }
  for (const window of report.windows) {
    checks.push({
      name: `window: ${window.label || "(unnamed)"}`,
      ok: window.checks.every((check) => check.ok),
      detail: window.checks
        .filter((check) => !check.ok)
        .map((check) => `${check.name}: ${check.detail ?? ""}`)
        .join("; "),
    });
  }
  return checks;
}

base.describe.configure({ mode: "serial" });

/*
 * One browser context for the whole file (one worker, serial): a fresh context per test would make
 * the dev server ship the table's ~900 modules again every time. The page is still reloaded for
 * every save, so the table is opened fresh, exactly as "Load game" does.
 */
let sharedContext: BrowserContext | null = null;
let sharedPage: Page | null = null;
let pageErrors: string[] = [];
/** Non-OK HTTP responses (a browser "Failed to load resource" console line names no URL). */
const failedRequests: { status: number; url: string }[] = [];

base.beforeAll(async ({ browser }) => {
  sharedContext = await browser.newContext({
    baseURL: BASE_URL,
    viewport: SIZES[0],
    // The sweep photographs a window at rest: the checks are layout/readability, not animation.
    reducedMotion: "reduce",
  });
  await sharedContext.addInitScript(() => {
    // Photograph the window at rest: skip the intro/replay cinematics and the tour.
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
  // Warm the dev server's module graph once, outside the timed tests (the first navigation in a
  // fresh context is the expensive one).
  await sharedPage.goto("/game");
});

base.afterAll(async () => {
  await sharedContext?.close();
  sharedContext = null;
  sharedPage = null;
});

/**
 * Opens the saved game in the table.
 *
 * The save is loaded into the server first and the table is then opened in a fresh document: every
 * screenshot starts from a clean page (no reveal watcher, cinematic or stale panel of the previous
 * game can leak in), which is what "Load game" does for a player. The browser context is shared so
 * the dev server's modules come from cache instead of being downloaded per save.
 */
async function openTable(page: Page, file: string): Promise<string | null> {
  const started = Date.now();
  const response = await page.request.post("/bot/saves/load", { data: { name: file } });
  if (!response.ok()) {
    return `POST /saves/load ${response.status()}: ${(await response.text()).slice(0, 300)}`;
  }
  const afterPost = Date.now();
  // A fresh document per save: no state of the previous game (reveal watchers, cinematics,
  // stale panels) can leak into this screenshot.
  const ready = page
    .waitForResponse((response) => response.url().includes("/web-data") && response.ok(), {
      timeout: 40_000,
    })
    .catch(() => null);
  await page.goto("/game");
  await ready;
  const afterNavigation = Date.now();
  await page
    .waitForFunction(() => document.querySelector("[aria-label='Loading']") === null, null, {
      timeout: 20_000,
    })
    .catch(() => undefined);
  if (process.env.AUDIT_DEBUG) {
    console.log(
      `[audit] open ${file.slice(0, 40)}: post ${afterPost - started} ms, nav ${afterNavigation - afterPost} ms, loading ${Date.now() - afterNavigation} ms`,
    );
  }
  return null;
}

for (const content of ["official", "flows", "pax"]) {
  const group = snapshots.filter((snap) => snap.content === content);
  if (group.length === 0) continue;
  base.describe(`[${content}]`, () => {
    for (const snapshot of group) {
      base(`[${content}] ${snapshot.key} · ${snapshot.file}`, async () => {
        base.setTimeout(120_000);
        const page = sharedPage;
        if (page === null) throw new Error("the shared audit page was not created");
        const errors = pageErrors;
        const errorsBefore = errors.length;
        const requestsBefore = failedRequests.length;

        counters.snapshots += 1;
        let loadError: string | null = null;
        try {
          loadError = await openTable(page, snapshot.file);
          if (loadError === null) counters.loaded += 1;
        } catch (error) {
          loadError = `harness: ${(error as Error).message}`;
        }

        const expected = primarySegment(snapshot.key);
        const marker = expected ? markerFor(expected) : null;

        for (const size of SIZES) {
          const png = path.join(SHOTS, snapshot.content, `${shotName(snapshot)}__${size.width}.png`);
          const json = path.join(SHOTS, snapshot.content, `${shotName(snapshot)}__${size.width}.json`);
          let report: PageInspection = {
            viewport: { width: size.width, height: size.height },
            candidates: 0,
            windows: [],
            expectedSeen: null,
          };
          if (loadError === null) {
            try {
              await page.setViewportSize({ width: size.width, height: size.height });
              if (snapshot.key.includes(HEAVY_TOKENS_SUFFIX)) await openPlayerBoard(page);
              const fixtureBand =
                size.width === 1920 && snapshot.content === "official" && snapshot.key === "phase=strategy";
              if (fixtureBand) await page.evaluate(mountBandFixture);
              const settleStarted = Date.now();
              report = await settle(page, marker);
              if (fixtureBand) await page.evaluate(removeBandFixture);
              if (process.env.AUDIT_DEBUG) {
                console.log(
                  `[audit] ${snapshot.file} ${size.width}: settle ${Date.now() - settleStarted} ms, ${report.windows.length} window(s)`,
                );
              }
              await page.screenshot({ path: png });
              counters.screenshots += 1;
            } catch (error) {
              errors.push(`harness: ${(error as Error).message}`);
            }
          }
          const checks = verdict(report, expected, marker);
          writeJson(json, {
            run: RUN_ID,
            key: snapshot.key,
            content: snapshot.content,
            game_content: snapshot.gameContent,
            file: snapshot.file,
            seat: snapshot.seat,
            seats: snapshot.seats,
            scenario: snapshot.scenario,
            phase: snapshot.phase,
            round: snapshot.round,
            width: size.width,
            height: size.height,
            png: path.relative(REPO, png).replace(/\\/g, "/"),
            load_error: loadError,
            expected_surface: expected,
            expected_marker:
              marker === null
                ? null
                : `${marker.selector}${marker.text ? ` [text: ${marker.text}]` : ""}`,
            expected_seen: report.expectedSeen,
            windows: report.windows,
            warnings: layoutWarnings(report),
            band_count: report.bands?.length ?? 0,
            console_errors: errors.slice(errorsBefore),
            failed_requests: failedRequests.slice(requestsBefore),
            checks,
          });
          counters.windows += report.windows.length;
          counters.failedChecks += checks.filter((check) => !check.ok).length;
        }
      });
    }
  });
}

/**
 * T-0709: the previous catalogue's `last_full_run`, so a narrowed `AUDIT_ONLY` run keeps the
 * last full sweep's id instead of forgetting it; `null` when no readable catalogue exists.
 */
function previousLastFullRun(): string | null {
  try {
    const file = path.join(SHOTS, "catalogue.json");
    if (!fs.existsSync(file)) return null;
    const prior = JSON.parse(fs.readFileSync(file, "utf8")) as { last_full_run?: unknown };
    return typeof prior.last_full_run === "string" && prior.last_full_run
      ? prior.last_full_run
      : null;
  } catch {
    return null;
  }
}

base.afterAll(() => {
  const failed = counters.failedChecks;
  const lastFullRun = only.length === 0 ? RUN_ID : previousLastFullRun();
  // Coverage describes what the INDEXES contain (every key the sweep is meant to reach), not just
  // the tests of this run: a narrowed `AUDIT_ONLY` run must not report kinds as "never seen".
  const seenKeys = [...new Set(collected.snapshots.map((snap) => snap.key))];
  const coverage = CATALOGUE.map((group) => {
    const seen = new Set<string>();
    for (const key of seenKeys) for (const value of seenForGroup(key, group.group)) seen.add(value);
    const never = group.values.filter((value) => !seen.has(value));
    return { ...group, seen: [...seen].sort(), never };
  });
  writeJson(path.join(SHOTS, "catalogue.json"), {
    generated: new Date().toISOString(),
    run: RUN_ID,
    only,
    last_full_run: lastFullRun,
    counts: { ...counters, failedChecks: failed },
    missing_indexes: collected.missing,
    keys: seenKeys.length,
    snapshots: collected.snapshots.length,
    coverage,
    never: coverage.flatMap((group) =>
      group.closed ? group.never.map((value) => `${group.group.split(" ")[0]}=${value}`) : [],
    ),
  });

  // The tooling proof: the harness must have produced a real sweep.
  expect(counters.snapshots, "tests ran").toBeGreaterThan(0);
  expect(counters.loaded, "at least one save loaded through POST /saves/load").toBeGreaterThan(0);
  expect(counters.windows, "at least one decision window rendered in the real UI").toBeGreaterThan(0);
  expect(counters.screenshots, "screenshots were written").toBeGreaterThan(0);
});
