import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { PhaseNoticePanel } from "./PhaseNoticePanel";

describe("PhaseNoticePanel auto-dismiss (T-0886)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    useAppStore.setState({ notice: null });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("a plain info notice keeps the default 6 s", () => {
    render(<PhaseNoticePanel />);
    void act(() => useAppStore.getState().setNotice("Hint.", "info"));
    expect(screen.getByText("Hint.")).toBeTruthy();
    void act(() => vi.advanceTimersByTime(4000));
    expect(screen.getByText("Hint.")).toBeTruthy();
    void act(() => vi.advanceTimersByTime(2000 + 320));
    expect(screen.queryByText("Hint.")).toBeNull();
  });

  it("a window-result notice (ttlMs) dismisses in ~4 s and lets map clicks through", () => {
    render(<PhaseNoticePanel />);
    void act(() => useAppStore.getState().setNotice("Direct Hit resolved.", "info", 4000));
    expect(screen.getByText("Direct Hit resolved.")).toBeTruthy();
    // The box lets clicks through to the map; only the close button catches.
    const panel = screen.getByRole("status").firstElementChild;
    expect(panel?.getAttribute("style")).toContain("pointer-events: none");
    const close = screen.getByRole("button", { name: "Dismiss message" });
    expect(close.getAttribute("style")).toContain("pointer-events: auto");
    void act(() => vi.advanceTimersByTime(3999));
    expect(screen.getByText("Direct Hit resolved.")).toBeTruthy();
    void act(() => vi.advanceTimersByTime(1 + 320)); // 4 s + fade-out
    expect(screen.queryByText("Direct Hit resolved.")).toBeNull();
  });

  it("the close button still dismisses a click-through notice", () => {
    render(<PhaseNoticePanel />);
    void act(() => useAppStore.getState().setNotice("Direct Hit resolved.", "info", 4000));
    fireEvent.click(screen.getByRole("button", { name: "Dismiss message" }));
    void act(() => vi.advanceTimersByTime(320));
    expect(screen.queryByText("Direct Hit resolved.")).toBeNull();
  });

  it("an error notice keeps the longer 6 s", () => {
    render(<PhaseNoticePanel />);
    void act(() => useAppStore.getState().setNotice("Not allowed.", "error"));
    expect(screen.getByText("Not allowed.")).toBeTruthy();
    void act(() => vi.advanceTimersByTime(4000));
    expect(screen.getByText("Not allowed.")).toBeTruthy();
    void act(() => vi.advanceTimersByTime(2000 + 320));
    expect(screen.queryByText("Not allowed.")).toBeNull();
  });
});
