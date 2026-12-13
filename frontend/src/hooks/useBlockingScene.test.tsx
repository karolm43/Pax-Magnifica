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
