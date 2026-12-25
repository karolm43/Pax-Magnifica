/*
 * Game-screen preload scheduling (T-0924): never before the old 1200 ms, then at
 * the first moment no picture in the room is loading (pictures added later are
 * looked at again on every load), capped at 2.5 s; cancelled when leaving the
 * room; StrictMode's throwaway effect loads nothing.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const imported = vi.hoisted(() => ({ count: 0 }));

async function freshPreload() {
  vi.resetModules();
  imported.count = 0;
  const factory = () => {
    imported.count += 1;
    return { default: () => null };
  };
  vi.doMock("./GameMapPage", factory);
  return import("./StartScreen.preload");
}

function picture(): {
  img: HTMLImageElement;
  finish: () => void;
  fail: () => void;
} {
  const img = document.createElement("img");
  let complete = false;
  Object.defineProperty(img, "complete", {
    get: () => complete,
    configurable: true,
  });
  const finish = () => {
    if (complete) return;
    complete = true;
    img.dispatchEvent(new Event("load"));
  };
  const fail = () => {
    if (complete) return;
    complete = true;
    img.dispatchEvent(new Event("error"));
  };
  return { img, finish, fail };
}

function completePicture(): HTMLImageElement {
  const img = document.createElement("img");
  Object.defineProperty(img, "complete", { value: true, configurable: true });
  return img;
}

function room(...images: HTMLImageElement[]): HTMLDivElement {
  const root = document.createElement("div");
  root.append(...images);
  document.body.append(root);
  return root;
}

const flush = async () => {
  await vi.dynamicImportSettled();
  await Promise.resolve();
};

beforeEach(() => {
  vi.useFakeTimers();
  document.body.innerHTML = "";
});

afterEach(() => {
  vi.useRealTimers();
});

describe("preloadGameScreen", () => {
  it.each([
    ["an empty room", () => room()],
    ["only pictures that already loaded", () => room(completePicture())],
  ])("%s starts at 1200 ms, never earlier", async (_name, makeRoom) => {
    const { preloadGameScreen } = await freshPreload();
    const cancel = preloadGameScreen(makeRoom());

    await vi.advanceTimersByTimeAsync(1199);
    await flush();
    expect(imported.count).toBe(0);

    await vi.advanceTimersByTimeAsync(1);
    await flush();
    expect(imported.count).toBe(1);
    cancel();
  });

  it("waits for a loading picture, and a picture added later is looked at again", async () => {
    const { preloadGameScreen } = await freshPreload();
    const first = picture();
    const root = room(first.img);
    const cancel = preloadGameScreen(root);

    await vi.advanceTimersByTimeAsync(1200);
    await flush();
    expect(imported.count).toBe(0); // the first picture is still loading

    // A second picture appears while we wait; the first finishes, but the room
    // is looked at again at that moment and the late picture still holds it.
    const late = picture();
    root.append(late.img);
    first.finish();
    await flush();
    expect(imported.count).toBe(0);

    late.finish();
    await flush();
    expect(imported.count).toBe(1);
    cancel();
  });

  it("a broken first candidate waits for the replacement portrait", async () => {
    const { preloadGameScreen } = await freshPreload();
    const first = picture();
    const root = room(first.img);
    const cancel = preloadGameScreen(root);

    await vi.advanceTimersByTimeAsync(1200);
    await flush();
    expect(imported.count).toBe(0);

    // The error event fires before FactionThumb swaps in its next candidate: the
    // broken picture is complete, so an error must not start the preload.
    first.fail();
    await flush();
    expect(imported.count).toBe(0);

    const replacement = picture();
    root.append(replacement.img);
    await flush();
    expect(imported.count).toBe(0); // the replacement is still loading

    replacement.finish();
    await flush();
    expect(imported.count).toBe(1);
    cancel();
  });

  it("a hanging picture is released by the 2.5 s ceiling", async () => {
    const { preloadGameScreen } = await freshPreload();
    const { img } = picture();
    const cancel = preloadGameScreen(room(img));

    await vi.advanceTimersByTimeAsync(2499);
    await flush();
    expect(imported.count).toBe(0);

    await vi.advanceTimersByTimeAsync(1);
    await flush();
    expect(imported.count).toBe(1);
    cancel();
  });

  it("leaving the room cancels the wait, the listeners and the ceiling", async () => {
    const { preloadGameScreen } = await freshPreload();

    // Before the earliest start.
    const earlyCancel = preloadGameScreen(room());
    earlyCancel();
    await vi.advanceTimersByTimeAsync(5000);
    await flush();
    expect(imported.count).toBe(0);

    // While a picture is still loading after the earliest start.
    const { img, finish } = picture();
    const cancel = preloadGameScreen(room(img));
    await vi.advanceTimersByTimeAsync(1200);
    cancel();
    finish();
    await vi.advanceTimersByTimeAsync(5000);
    await flush();
    expect(imported.count).toBe(0);
  });

  it("StrictMode's first effect is cleaned up and the second loads the game screen once", async () => {
    const { preloadGameScreen } = await freshPreload();
    const root = room();
    const cancelFirst = preloadGameScreen(root); // StrictMode's throwaway first effect
    expect(vi.getTimerCount()).toBeGreaterThan(0);
    cancelFirst();
    expect(vi.getTimerCount()).toBe(0); // its timers and listeners are gone
    const cancel = preloadGameScreen(root);

    await vi.advanceTimersByTimeAsync(1200);
    await flush();
    expect(imported.count).toBe(1);
    expect(vi.getTimerCount()).toBe(0);
    cancel();
  });
});
