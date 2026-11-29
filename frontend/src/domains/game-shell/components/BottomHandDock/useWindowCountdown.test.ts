import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useWindowCountdown } from "./useWindowCountdown";

describe("useWindowCountdown (RULES.md 54.11, 54.13)", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("asks for release only at zero without the bluff probe", () => {
    const onExpire = vi.fn();
    renderHook(() => useWindowCountdown("w1", 5, onExpire));
    act(() => {
      vi.advanceTimersByTime(4000);
    });
    expect(onExpire).not.toHaveBeenCalled();
    act(() => {
      vi.advanceTimersByTime(1250);
    });
    expect(onExpire).toHaveBeenCalledTimes(1);
  });

  it("probes the server once per second when the window may close early (bluff auto-pass)", () => {
    const onExpire = vi.fn();
    renderHook(() => useWindowCountdown("w1", 20, onExpire, false, true));
    act(() => {
      vi.advanceTimersByTime(3100);
    });
    expect(onExpire).toHaveBeenCalledTimes(3);
  });

  it("does not probe while the window is frozen", () => {
    const onExpire = vi.fn();
    renderHook(() => useWindowCountdown("w1", 20, onExpire, true, true));
    act(() => {
      vi.advanceTimersByTime(3100);
    });
    expect(onExpire).not.toHaveBeenCalled();
  });
});
