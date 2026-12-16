import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useCoveringWindowOpen } from "./useCoveringWindow";

afterEach(() => {
  document.body.innerHTML = "";
});

describe("useCoveringWindowOpen (T-0569)", () => {
  it("is false with no covering panel, true while data-covering-window is in the DOM, false after it leaves", async () => {
    const { result } = renderHook(() => useCoveringWindowOpen());
    expect(result.current).toBe(false);

    const panel = document.createElement("div");
    panel.setAttribute("data-covering-window", "");
    await act(() => {
      document.body.append(panel);
      return Promise.resolve();
    });
    expect(result.current).toBe(true);

    await act(() => {
      panel.remove();
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
  });

  it("sees a covering panel already on the page when it mounts", () => {
    const panel = document.createElement("div");
    panel.setAttribute("data-covering-window", "");
    document.body.append(panel);
    const { result } = renderHook(() => useCoveringWindowOpen());
    expect(result.current).toBe(true);
  });

  it("follows the marker attribute coming and going on the same element", async () => {
    const panel = document.createElement("div");
    document.body.append(panel);
    const { result } = renderHook(() => useCoveringWindowOpen());
    expect(result.current).toBe(false);

    await act(() => {
      panel.setAttribute("data-covering-window", "");
      return Promise.resolve();
    });
    expect(result.current).toBe(true);

    await act(() => {
      panel.removeAttribute("data-covering-window");
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
  });
});
