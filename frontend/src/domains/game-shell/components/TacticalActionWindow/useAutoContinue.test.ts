import { StrictMode, createElement, type ReactNode } from "react";
import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAutoContinue } from "./useAutoContinue";

const mocks = vi.hoisted(() => ({
  spectator: false,
  deskColor: "red" as string | undefined,
  network: true,
  meLoaded: true,
}));

vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({
    data: mocks.meLoaded
      ? { network: mocks.network, spectator: mocks.spectator }
      : undefined,
  }),
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => (mocks.deskColor ? { faction: "sol", color: mocks.deskColor } : undefined),
}));
vi.mock("@/state/appStore", () => ({
  useAppStore: (selector: (state: Record<string, unknown>) => unknown) =>
    selector({ setSpectator: vi.fn() }),
}));

const strict = ({ children }: { children: ReactNode }) =>
  createElement(StrictMode, null, children);

function flush() {
  return act(async () => {
    await Promise.resolve();
  });
}

function waitTick() {
  return act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

describe("useAutoContinue (T-0639)", () => {
  beforeEach(() => {
    mocks.spectator = false;
    mocks.deskColor = "red";
    mocks.network = true;
    mocks.meLoaded = true;
  });
  afterEach(() => vi.clearAllMocks());

  it("fires the next-step action once when auto-continue turns true, with no retry loop", async () => {
    const onNext = vi.fn(async () => {});
    const { result, rerender } = renderHook(
      ({ enabled }) =>
        useAutoContinue({
          enabled,
          stepKey: "101:MOVEMENT",
          activePlayerColor: "red",
          onNext,
        }),
      { initialProps: { enabled: false } },
    );
    expect(onNext).not.toHaveBeenCalled();

    rerender({ enabled: true });
    await waitFor(() => expect(onNext).toHaveBeenCalledTimes(1));
    // The mocked advance left the step unchanged: the hook reports failure (manual fallback),
    // it does not fire again.
    await waitFor(() => expect(result.current).toBe("failed"));

    rerender({ enabled: true });
    rerender({ enabled: false });
    rerender({ enabled: true });
    await flush();
    expect(onNext).toHaveBeenCalledTimes(1);
  });

  it("is StrictMode-safe: a double mount advances only once", async () => {
    const onNext = vi.fn(async () => {});
    renderHook(
      () =>
        useAutoContinue({
          enabled: true,
          stepKey: "101:MOVEMENT",
          activePlayerColor: "red",
          onNext,
        }),
      { wrapper: strict },
    );
    await waitFor(() => expect(onNext).toHaveBeenCalledTimes(1));
    await flush();
    expect(onNext).toHaveBeenCalledTimes(1);
  });

  it("reports failed and does not loop when the call rejects", async () => {
    const onNext = vi.fn().mockRejectedValue(new Error("422"));
    const { result, rerender } = renderHook(
      ({ enabled }) =>
        useAutoContinue({
          enabled,
          stepKey: "101:MOVEMENT",
          activePlayerColor: "red",
          onNext,
        }),
      { initialProps: { enabled: true } },
    );
    await waitFor(() => expect(result.current).toBe("failed"));
    expect(onNext).toHaveBeenCalledTimes(1);

    rerender({ enabled: true });
    await flush();
    expect(onNext).toHaveBeenCalledTimes(1);
  });

  it("reports failed when the advance resolved but the step did not change", async () => {
    const onNext = vi.fn(async () => {});
    const { result } = renderHook(() =>
      useAutoContinue({
        enabled: true,
        stepKey: "101:MOVEMENT",
        activePlayerColor: "red",
        onNext,
      }),
    );
    await waitFor(() => expect(result.current).toBe("failed"));
    expect(onNext).toHaveBeenCalledTimes(1);
  });

  it("does not report failure when the step changes after the advance resolves", async () => {
    const onNext = vi.fn(async () => {});
    const { result, rerender } = renderHook(
      ({ stepKey }) =>
        useAutoContinue({
          enabled: stepKey === "101:MOVEMENT",
          stepKey,
          activePlayerColor: "red",
          onNext,
        }),
      { initialProps: { stepKey: "101:MOVEMENT" } },
    );
    await waitFor(() => expect(onNext).toHaveBeenCalledTimes(1));
    rerender({ stepKey: "101:SPACE_COMBAT" });
    await waitTick();
    expect(result.current).toBe("idle");
    expect(onNext).toHaveBeenCalledTimes(1);
  });

  it("waits while the flow is held (e.g. a reaction pause) and fires when it closes", async () => {
    const onNext = vi.fn(async () => {});
    const { result, rerender } = renderHook(
      ({ enabled }) =>
        useAutoContinue({
          enabled,
          stepKey: "101:MOVEMENT",
          activePlayerColor: "red",
          onNext,
        }),
      { initialProps: { enabled: false } },
    );
    await flush();
    expect(onNext).not.toHaveBeenCalled();

    rerender({ enabled: true });
    await waitFor(() => expect(onNext).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(result.current).toBe("failed"));
  });

  it("fires again for a new step entry after the first one", async () => {
    const onNext = vi.fn(async () => {});
    const { rerender } = renderHook(
      ({ stepKey }) =>
        useAutoContinue({ enabled: true, stepKey, activePlayerColor: "red", onNext }),
      { initialProps: { stepKey: "101:MOVEMENT" } },
    );
    await waitFor(() => expect(onNext).toHaveBeenCalledTimes(1));
    rerender({ stepKey: "101:SPACE_COMBAT" });
    await waitFor(() => expect(onNext).toHaveBeenCalledTimes(2));
  });

  it("never fires for a spectator", async () => {
    mocks.spectator = true;
    const onNext = vi.fn(async () => {});
    renderHook(() =>
      useAutoContinue({
        enabled: true,
        stepKey: "101:MOVEMENT",
        activePlayerColor: "red",
        onNext,
      }),
    );
    await flush();
    expect(onNext).not.toHaveBeenCalled();
  });

  it("never fires for another player's turn", async () => {
    mocks.deskColor = "blue";
    const onNext = vi.fn(async () => {});
    renderHook(() =>
      useAutoContinue({
        enabled: true,
        stepKey: "101:MOVEMENT",
        activePlayerColor: "red",
        onNext,
      }),
    );
    await flush();
    expect(onNext).not.toHaveBeenCalled();
  });

  it("waits for /network/me before deciding who owns the turn", async () => {
    mocks.meLoaded = false;
    const onNext = vi.fn(async () => {});
    renderHook(() =>
      useAutoContinue({
        enabled: true,
        stepKey: "101:MOVEMENT",
        activePlayerColor: "red",
        onNext,
      }),
    );
    await flush();
    expect(onNext).not.toHaveBeenCalled();
  });
});
