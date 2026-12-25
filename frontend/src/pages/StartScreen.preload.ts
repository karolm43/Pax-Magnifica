/*
 * Preload of the lazily imported game screen (T-0924).
 *
 * The lobby room is entered first: its pictures (faction portraits, emblems) must be
 * on screen before the game screen — hundreds of modules on a cold Vite server —
 * starts to load. The preload never starts before the old fixed 1200 ms; from then
 * on it starts at the first moment no picture in the room is loading, and every
 * load looks at the room again, so pictures added later count too. A loading
 * picture can hold it to 2500 ms at most: a lazy picture below the fold is never
 * complete, and "Start game" never waits for the preload (pressing it early loads
 * the screen as before).
 */
const PRELOAD_EARLIEST_MS = 1200;
const PRELOAD_LATEST_MS = 2500;

export function preloadGameScreen(root: Element | null): () => void {
  let cancelled = false;
  const timers: number[] = [];
  const pending = () =>
    root !== null && [...root.querySelectorAll("img")].some((img) => !img.complete);

  function cleanup() {
    cancelled = true;
    timers.forEach((id) => window.clearTimeout(id));
    root?.removeEventListener("load", check, true);
  }
  function fire() {
    if (cancelled) return;
    cleanup();
    // A failed preload is harmless: the route retries on its own.
    void import("./GameMapPage").catch(() => undefined);
  }
  function check() {
    if (!cancelled && !pending()) fire();
  }

  timers.push(
    window.setTimeout(() => {
      root?.addEventListener("load", check, true);
      check();
    }, PRELOAD_EARLIEST_MS),
    window.setTimeout(fire, PRELOAD_LATEST_MS),
  );
  return cleanup;
}
