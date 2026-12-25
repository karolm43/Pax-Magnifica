import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { NOTICE_MS } from "../Notifications/notices";
import { PhaseNoticePanel } from "./PhaseNoticePanel";

const say = (text: string, kind: "error" | "info") => act(() => useAppStore.getState().setNotice(text, kind));

describe("PhaseNoticePanel (pages without a game table)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    useAppStore.setState({ notice: null });
  });
  afterEach(() => void vi.useRealTimers());

  it.each(["error", "info"] as const)("an %s message leaves by itself", (kind) => {
    render(<PhaseNoticePanel />);
    say("Hint.", kind);
    expect(screen.getByRole("status")).toHaveTextContent("Hint.");
    act(() => void vi.advanceTimersByTime(NOTICE_MS - 100));
    expect(screen.getByText("Hint.")).toBeTruthy();
    act(() => void vi.advanceTimersByTime(200));
    expect(screen.queryByText("Hint.")).toBeNull();
  });

  it("can be closed, and the same text comes again after the next refusal", () => {
    render(<PhaseNoticePanel />);
    say("Not allowed.", "error");
    act(() => void vi.advanceTimersByTime(100));
    fireEvent.click(screen.getByRole("button", { name: "Dismiss message" }));
    expect(screen.queryByText("Not allowed.")).toBeNull();
    say("Not allowed.", "error");
    expect(screen.getByText("Not allowed.")).toBeTruthy();
  });
});
