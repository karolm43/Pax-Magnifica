/**
 * The trailer's camera, run inside the page while the window is recorded in real time (T-0264,
 * `docs/trailer/RULES.md` section 1). It drives the map's own camera, the app's `zoomLevel`
 * store and the `[data-table-scroller]` scroll position, never the mouse and never ffmpeg.
 *
 * A move cannot tween `zoomLevel` frame by frame: every zoom change re-renders the whole map in
 * React, measured at 93 ms per frame on shot 20 (8 fps). So a move sets the final zoom once and
 * lets the compositor do the motion:
 *
 * 1. In one task, before the next paint: `zoomLevel = to`, React commits, the scroller centres
 *    the focus tile (clamped at the board's edge like any scroll).
 * 2. Still before that paint, the board gets `translate + scale` that maps the new layout back
 *    onto the frame the viewer was looking at (the focus tile where it was, the board at
 *    `from / to` of its size), so nothing jumps.
 * 3. A Web Animation eases that transform to none. It runs on the compositor at the display
 *    rate whatever the main thread is doing, and it ends exactly on the real `to` layout, drawn
 *    at full resolution (the board is rastered at its final size and only ever shown smaller).
 *
 * `import("/src/state/appStore.ts")` resolves in the Vite dev server to the module instance the
 * app uses. The page code is a self-invoking expression because Playwright evaluates string
 * expressions (an arrow function would be returned, not run).
 */
import type { Page } from "playwright";

export type CameraMove = {
  /** Zoom of the frame on screen when the move starts (the last {@link placeCamera}). */
  from: number;
  to: number;
  /** Map position the move closes in on (`000` = Mecatol Rex). */
  focus: string;
  ms: number;
  /** CSS easing of the move; the default eases in and out. */
  easing?: string;
};

function position(focus: string): string {
  if (!/^\d{3}$/.test(focus)) throw new Error(`bad map position ${focus}`);
  return focus;
}

/** Shared page-side helpers: the store, the commit wait, the board and the centring. */
function pageCamera(focus: string): string {
  return `
    const mod = await import("/src/state/appStore.ts");
    const scroller = document.querySelector("[data-table-scroller]");
    if (!scroller) throw new Error("no map scroller");
    const committed = async () => {
      for (let i = 0; i < 4; i += 1) await new Promise((r) => queueMicrotask(r));
    };
    const tileCentre = () => {
      const tile = document.querySelector("#tile-${position(focus)} [data-map-tile-visual]");
      if (!tile) throw new Error("no map tile ${focus}");
      const t = tile.getBoundingClientRect();
      return { x: t.left + t.width / 2, y: t.top + t.height / 2 };
    };
    const centre = () => {
      const c = tileCentre();
      const a = scroller.getBoundingClientRect();
      scroller.scrollLeft += c.x - (a.left + a.width / 2);
      scroller.scrollTop += c.y - (a.top + a.height / 2);
    };
    const board = () => {
      const el = [...scroller.children].find((c) => c.querySelector("[data-map-tile-visual]"));
      if (!el) throw new Error("no board inside the map scroller");
      return el;
    };`;
}

/** Puts the camera at `zoom` centred on `focus` before a take, and waits two frames. */
export async function placeCamera(page: Page, zoom: number, focus: string): Promise<void> {
  await page.evaluate(
    `(async () => {
      ${pageCamera(focus)}
      for (const a of board().getAnimations()) a.cancel();
      board().style.transform = "";
      mod.useAppStore.setState({ zoomLevel: ${Number(zoom)} });
      await committed();
      centre();
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
      centre();
    })()`,
  );
}

/**
 * The whole galaxy at `zoom`, centred in the frame. When the board is smaller than the frame the
 * scroller cannot centre it (scroll stops at 0), so the rest is a `translate` on the board; the
 * next {@link armCamera} starts from it and eases it away.
 */
export async function placeGalaxy(page: Page, zoom: number): Promise<void> {
  await page.evaluate(
    `(async () => {
      ${pageCamera("000")}
      const el = board();
      for (const a of el.getAnimations()) a.cancel();
      el.style.transform = "";
      mod.useAppStore.setState({ zoomLevel: ${Number(zoom)} });
      await committed();
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
      const rects = [...document.querySelectorAll("[data-map-tile-visual]")].map((e) =>
        e.getBoundingClientRect(),
      );
      const cx = (Math.min(...rects.map((r) => r.left)) + Math.max(...rects.map((r) => r.right))) / 2;
      const cy = (Math.min(...rects.map((r) => r.top)) + Math.max(...rects.map((r) => r.bottom))) / 2;
      scroller.scrollLeft += cx - innerWidth / 2;
      scroller.scrollTop += cy - innerHeight / 2;
      await new Promise((r) => requestAnimationFrame(r));
      const after = [...document.querySelectorAll("[data-map-tile-visual]")].map((e) =>
        e.getBoundingClientRect(),
      );
      const ax = (Math.min(...after.map((r) => r.left)) + Math.max(...after.map((r) => r.right))) / 2;
      const ay = (Math.min(...after.map((r) => r.top)) + Math.max(...after.map((r) => r.bottom))) / 2;
      el.style.transform = "translate(" + (innerWidth / 2 - ax) + "px, " + (innerHeight / 2 - ay) + "px)";
    })()`,
  );
}

/**
 * Starts a push-in (or pull-out) and returns once its first frame is set; the compositor plays
 * it while the harness goes on with the scene. {@link cameraDone} waits for the end.
 */
export async function moveCamera(page: Page, move: CameraMove): Promise<void> {
  await armCamera(page, move);
  await playCamera(page);
}

/**
 * Steps 1 and 2 of a move without the motion: the zoom switch (the one expensive React
 * re-render) happens now and the frame on screen does not change. Arm while something covers
 * the board (a hero's portrait scene), then {@link playCamera} when it clears.
 */
export async function armCamera(page: Page, move: CameraMove): Promise<void> {
  const easing = JSON.stringify(move.easing ?? "cubic-bezier(0.65, 0, 0.35, 1)");
  await page.evaluate(
    `(async () => {
      ${pageCamera(move.focus)}
      const from = ${Number(move.from)};
      const to = ${Number(move.to)};
      const ms = ${Math.max(1, Number(move.ms))};
      const el = board();
      for (const a of el.getAnimations()) a.cancel();
      // Measured with any resting offset (placeGalaxy), then the offset goes: the animation's
      // first frame reproduces it, and the move eases it out with the zoom.
      const before = tileCentre();
      el.style.transform = "";
      const began = performance.now();
      mod.useAppStore.setState({ zoomLevel: to });
      await committed();
      centre();
      const after = tileCentre();
      const box = el.getBoundingClientRect();
      const s = from / to;
      el.style.transformOrigin = (after.x - box.left) + "px " + (after.y - box.top) + "px";
      const start = "translate(" + (before.x - after.x) + "px, " + (before.y - after.y) + "px) scale(" + s + ")";
      const anim = el.animate(
        [{ transform: start }, { transform: "translate(0px, 0px) scale(1)" }],
        { duration: ms, easing: ${easing}, fill: "none" },
      );
      anim.pause();
      window.__trailerArmed = { anim, ms, switchMs: performance.now() - began };
    })()`,
  );
}

/** Plays the armed move on the compositor. */
export async function playCamera(page: Page): Promise<void> {
  await page.evaluate(
    `(() => {
      const armed = window.__trailerArmed;
      if (!armed) throw new Error("playCamera: no armed camera move");
      window.__trailerArmed = null;
      const { anim, ms, switchMs } = armed;
      let frames = 0;
      const count = () => {
        if (anim.playState !== "running") return;
        frames += 1;
        requestAnimationFrame(count);
      };
      anim.play();
      requestAnimationFrame(count);
      window.__trailerCamera = anim.finished.then(() => ({ ms, mainFrames: frames, switchMs }));
    })()`,
  );
}

/**
 * A camera for interface shots (setup wizard, Components library): the whole page (`body`, so
 * portals and modals come along) is scaled and moved so one element sits in the middle of the
 * frame at `scale`. Moves ease on the compositor (Web Animation) and rest on the exact transform,
 * where Chromium re-rasterises the text sharp at the new scale. Calling it again after the layout
 * changed (a PAX toggle rewrites a card) follows the element to its new place.
 *
 * `target` picks the element: a CSS selector, or `{ text }` for the innermost element whose own
 * text is exactly that (optionally inside `within`); the framing grows from it to the nearest
 * ancestor at least `minWidth` x `minHeight` CSS px (a card around its title).
 */
export type FocusTarget =
  | { selector: string }
  | { text: string; within?: string; minWidth?: number; minHeight?: number; maxWidth?: number };

export async function focusOn(
  page: Page,
  target: FocusTarget,
  scale: number,
  ms: number,
  offset: { x?: number; y?: number } = {},
): Promise<void> {
  const spec = JSON.stringify(target);
  await page.evaluate(
    `(async () => {
      const spec = ${spec};
      const body = document.body;
      const cam = window.__focusCam ?? { s: 1, x: 0, y: 0 };
      let el = null;
      if (spec.selector) {
        el = document.querySelector(spec.selector);
      } else {
        const scope = spec.within ? document.querySelector(spec.within) : document.body;
        const all = scope ? [...scope.querySelectorAll("*")] : [];
        el = all.find((e) => e.childElementCount === 0 && e.textContent.trim() === spec.text) ?? null;
        const minW = spec.minWidth ?? 0;
        const minH = spec.minHeight ?? 0;
        const maxW = spec.maxWidth ?? Infinity;
        while (el && el.parentElement && (el.getBoundingClientRect().width < minW * cam.s ||
               el.getBoundingClientRect().height < minH * cam.s) &&
               el.parentElement.getBoundingClientRect().width <= maxW * cam.s) {
          el = el.parentElement;
        }
      }
      if (!el) throw new Error("focusOn: nothing matches " + JSON.stringify(spec));
      const r = el.getBoundingClientRect();
      // Back to page coordinates (undo the current camera), then frame it at the new scale.
      const cx = ((r.left + r.width / 2) - cam.x) / cam.s;
      const cy = ((r.top + r.height / 2) - cam.y) / cam.s;
      const s = ${Number(scale)};
      const next = {
        s,
        x: innerWidth / 2 - s * cx + ${Number(offset.x ?? 0)},
        y: innerHeight / 2 - s * cy + ${Number(offset.y ?? 0)},
      };
      const css = (c) => "translate(" + c.x + "px, " + c.y + "px) scale(" + c.s + ")";
      body.style.transformOrigin = "0 0";
      const ms = ${Math.max(0, Number(ms))};
      if (ms > 0) {
        const anim = body.animate([{ transform: css(cam) }, { transform: css(next) }], {
          duration: ms,
          easing: "cubic-bezier(0.65, 0, 0.35, 1)",
        });
        body.style.transform = css(next);
        window.__focusCam = next;
        await anim.finished;
      } else {
        body.style.transform = css(next);
        window.__focusCam = next;
      }
    })()`,
  );
}

/** Eases the interface camera back to the plain page over `ms`. */
export async function relaxFocus(page: Page, ms: number): Promise<void> {
  await page.evaluate(
    `(async () => {
      const cam = window.__focusCam ?? { s: 1, x: 0, y: 0 };
      const css = (c) => "translate(" + c.x + "px, " + c.y + "px) scale(" + c.s + ")";
      const anim = document.body.animate(
        [{ transform: css(cam) }, { transform: css({ s: 1, x: 0, y: 0 }) }],
        { duration: ${Math.max(1, Number(ms))}, easing: "cubic-bezier(0.65, 0, 0.35, 1)" },
      );
      document.body.style.transform = "";
      window.__focusCam = null;
      await anim.finished;
    })()`,
  );
}

/** Back to the plain page: no transform on `body`. */
export async function clearFocus(page: Page): Promise<void> {
  await page.evaluate(
    "document.body.getAnimations().forEach((a) => a.cancel()); document.body.style.transform = ''; window.__focusCam = null;",
  );
}

/**
 * Keeps the element with exactly `text` (inside `within`) at its current place on screen while
 * the content around it changes size: a `ResizeObserver` (it runs after layout, before paint)
 * scrolls its scroll container by the drift in the same frame. A PAX toggle that grows the cards
 * above it then shows only the card itself changing. `unpin` stops it.
 */
export async function pinOnScreen(page: Page, text: string, within: string): Promise<void> {
  await page.evaluate(
    `(() => {
      const text = ${JSON.stringify(text)};
      const scope = document.querySelector(${JSON.stringify(within)});
      if (!scope) throw new Error("pinOnScreen: no " + ${JSON.stringify(within)});
      const find = () =>
        [...scope.querySelectorAll("*")].find(
          (e) => e.childElementCount === 0 && e.textContent.trim() === text,
        ) ?? null;
      const first = find();
      if (!first) throw new Error("pinOnScreen: no " + text);
      let scroller = first.parentElement;
      while (scroller && !(scroller.scrollHeight > scroller.clientHeight &&
             /(auto|scroll)/.test(getComputedStyle(scroller).overflowY))) {
        scroller = scroller.parentElement;
      }
      if (!scroller) throw new Error("pinOnScreen: no scroll container around " + text);
      const top = first.getBoundingClientRect().top;
      const correct = () => {
        const el = find();
        if (!el) return;
        const s = (window.__focusCam ?? { s: 1 }).s;
        const drift = (el.getBoundingClientRect().top - top) / s;
        if (Math.abs(drift) > 0.5) scroller.scrollTop += drift;
      };
      // React's commit -> MutationObserver (a microtask, before paint; reading the rect forces the
      // new layout); late size changes (images) -> ResizeObserver, also before paint.
      const mutations = new MutationObserver(correct);
      mutations.observe(scroller, { subtree: true, childList: true, characterData: true });
      const sizes = new ResizeObserver(correct);
      for (const child of scroller.children) sizes.observe(child);
      window.__trailerPin?.disconnect();
      window.__trailerPin = {
        disconnect() {
          mutations.disconnect();
          sizes.disconnect();
        },
      };
    })()`,
  );
}

export async function unpin(page: Page): Promise<void> {
  await page.evaluate("window.__trailerPin?.disconnect(); window.__trailerPin = null;");
}

export type CameraStats = {
  /** Length of the move. */
  ms: number;
  /**
   * Main-thread animation frames during the move. The compositor plays the move at the display
   * rate regardless; a low count only says the page itself was busy.
   */
  mainFrames: number;
  /** Script time of the one-off zoom switch (React re-render) that starts the move. */
  switchMs: number;
};

/** Waits for the running {@link moveCamera} to end. */
export async function cameraDone(page: Page): Promise<CameraStats> {
  const raw = await page.evaluate(
    "(async () => JSON.stringify(await (window.__trailerCamera ?? Promise.resolve({ ms: 0, mainFrames: 0, switchMs: 0 }))))()",
  );
  return JSON.parse(String(raw)) as CameraStats;
}

/** One log line about the move. */
export function describeCamera(stats: CameraStats): string {
  const fps = stats.ms > 0 ? (stats.mainFrames * 1000) / stats.ms : 0;
  return (
    `camera ${stats.ms.toFixed(0)} ms on the compositor, zoom switch ${stats.switchMs.toFixed(0)} ms, ` +
    `main thread ${fps.toFixed(1)} fps meanwhile`
  );
}
