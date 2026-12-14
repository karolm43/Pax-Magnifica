import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useBlockingSceneOpen } from "./useBlockingScene";

afterEach(() => {
  document.body.innerHTML = "";
});

describe("useBlockingSceneOpen", () => {
  it("is false with no scene, true while a data-blocking-scene element is in the DOM, false again after it leaves", async () => {
    const { result } = renderHook(() => useBlockingSceneOpen());
    expect(result.current).toBe(false);

    const scene = document.createElement("div");
    scene.setAttribute("data-blocking-scene", "");
    await act(() => {
      document.body.append(scene);
      return Promise.resolve();
    });
    expect(result.current).toBe(true);

    await act(() => {
      scene.remove();
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
  });

  it("sees a scene that is already on the page when it mounts", () => {
    const scene = document.createElement("div");
    scene.setAttribute("data-blocking-scene", "");
    document.body.append(scene);
    const { result } = renderHook(() => useBlockingSceneOpen());
    expect(result.current).toBe(true);
  });
});

describe("useBlockingSceneOpen focus restore (T-0515)", () => {
  function button(label: string) {
    const el = document.createElement("button");
    el.textContent = label;
    document.body.append(el);
    return el;
  }

  function sceneWithButton() {
    const scene = document.createElement("div");
    scene.setAttribute("data-blocking-scene", "");
    const inside = document.createElement("button");
    inside.textContent = "Scene OK";
    scene.append(inside);
    return { scene, inside };
  }

  it("restores the pre-scene focus when the scene closes and focus is lost with it", async () => {
    const outside = button("Pick a planet");
    outside.focus();
    const { result } = renderHook(() => useBlockingSceneOpen());
    const { scene, inside } = sceneWithButton();

    await act(() => {
      document.body.append(scene);
      return Promise.resolve();
    });
    expect(result.current).toBe(true);
    // The scene takes focus (auto-focused OK button); that focus must not be remembered.
    inside.focus();
    expect(document.activeElement).toBe(inside);

    await act(() => {
      scene.remove();
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
    expect(document.activeElement).toBe(outside);
  });

  it("does nothing on close when the remembered element left the DOM meanwhile", async () => {
    const outside = button("Pick a planet");
    outside.focus();
    const { result } = renderHook(() => useBlockingSceneOpen());
    const { scene, inside } = sceneWithButton();
    await act(() => {
      document.body.append(scene);
      return Promise.resolve();
    });
    inside.focus();
    outside.remove();

    await act(() => {
      scene.remove();
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
    expect(document.activeElement).toBe(document.body);
  });

  it("a hook that mounts with the marker already up captures boot focus and restores it on close", async () => {
    const outside = button("Pick a planet");
    outside.focus();
    const { scene, inside } = sceneWithButton();
    document.body.append(scene);
    // The marker was already in the DOM when this instance mounted, so it never
    // observed a false -> true transition (the awaitingMapPick shape): the element
    // focused at mount is the fallback memory.
    const { result } = renderHook(() => useBlockingSceneOpen());
    expect(result.current).toBe(true);
    inside.focus();

    await act(() => {
      scene.remove();
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
    expect(document.activeElement).toBe(outside);
  });

  it("fallback: a scene whose marker never appears never blocks the hook and is released (false) throughout", async () => {
    const outside = button("Pick a planet");
    outside.focus();
    const { result } = renderHook(() => useBlockingSceneOpen());
    expect(result.current).toBe(false);

    // Scene content comes and goes without `data-blocking-scene` ever entering the
    // DOM (the awaitingMapPick marker never appears): the hook must never latch open.
    const unmarked = document.createElement("div");
    const inside = document.createElement("button");
    inside.textContent = "Unmarked scene button";
    unmarked.append(inside);
    await act(() => {
      document.body.append(unmarked);
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
    inside.focus();
    expect(document.activeElement).toBe(inside);

    await act(() => {
      unmarked.remove();
      return Promise.resolve();
    });
    // Released: still false, and no restore attempt (the hook never blocked).
    expect(result.current).toBe(false);
    expect(document.activeElement).toBe(document.body);
  });

  it("does not steal focus on close when a live element outside the scene already has it (T-0515 review)", async () => {
    const outside = button("Pick a planet");
    outside.focus();
    const { result } = renderHook(() => useBlockingSceneOpen());

    // Focus that never reaches the hook's own `focusin` listener (stopped on its way
    // to the document - another owner claimed/restored it first): the hook's memory
    // still points at the pick button, so only the lost-focus check stands between
    // screen-reader/keyboard users and a stolen focus.
    const hideFocus = (el: HTMLElement) => {
      const stop = (event: Event) => {
        if (event.target === el) event.stopPropagation();
      };
      document.addEventListener("focusin", stop, true);
      return () => document.removeEventListener("focusin", stop, true);
    };

    // Phase 1: a textbox outside the scene has focus when the scene closes.
    const textbox = document.createElement("input");
    textbox.type = "text";
    textbox.setAttribute("aria-label", "Search the board");
    document.body.append(textbox);
    const first = sceneWithButton();
    await act(() => {
      document.body.append(first.scene);
      return Promise.resolve();
    });
    expect(result.current).toBe(true);
    const unhideTextbox = hideFocus(textbox);
    textbox.focus();
    unhideTextbox();
    expect(document.activeElement).toBe(textbox);

    await act(() => {
      first.scene.remove();
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
    expect(document.activeElement).toBe(textbox);

    // Phase 2: same for a reaction-banner-like button outside the scene.
    const banner = button("React: play a card");
    const second = sceneWithButton();
    await act(() => {
      document.body.append(second.scene);
      return Promise.resolve();
    });
    expect(result.current).toBe(true);
    const unhideBanner = hideFocus(banner);
    banner.focus();
    unhideBanner();
    expect(document.activeElement).toBe(banner);

    await act(() => {
      second.scene.remove();
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
    expect(document.activeElement).toBe(banner);
  });
});
