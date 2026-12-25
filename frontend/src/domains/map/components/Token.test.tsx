import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

/*
 * A token's rule card opens 500 ms after the pointer enters. That open used to
 * mount the popover wrapper for the first time and remount the token's span, so
 * a press that started before the card appeared was released on a node that no
 * longer existed: the browser emitted no click and the press was lost.
 */
const forwardClickBelow = vi.hoisted(() => vi.fn());
vi.mock("./forwardClickBelow", () => ({ forwardClickBelow }));

import { Token } from "./Token";

const RULE_TEXT = /An unexplored reach of space/;
const TOKEN_NAME = "Frontier Token";

function renderToken() {
  render(<Token tokenId="frontier" x={0} y={0} zIndex={1} />);
}

/** The token element currently under the pointer. */
function token() {
  return screen.getByRole("button", { name: TOKEN_NAME });
}

/**
 * jsdom has no hit testing, so a press is played by hand. The browser delivers
 * the click to the node that took the press; when that node is gone by release
 * no click reaches React at all, which is the lost press this guards against.
 */
function press(element: HTMLElement) {
  fireEvent.mouseDown(element);
  return () => {
    fireEvent.mouseUp(element);
    fireEvent.click(element);
  };
}

describe("Token — hover details keep the first press", () => {
  afterEach(() => {
    vi.useRealTimers();
    forwardClickBelow.mockClear();
  });

  it("forwards a press that started before the 500 ms details opened", () => {
    vi.useFakeTimers();
    renderToken();

    // The pointer enters: the delay starts, the details are still closed.
    fireEvent.mouseOver(token());
    expect(screen.queryByText(RULE_TEXT)).toBeNull();

    // Press the node the pointer is on now.
    const pressed = token();
    const release = press(pressed);

    // The 500 ms elapses mid-press and the details open.
    act(() => {
      vi.advanceTimersByTime(500);
    });
    expect(screen.getByText(RULE_TEXT)).toBeInTheDocument();

    // The node that received the press must survive the open; a remount means
    // the browser has nowhere to deliver the click at release.
    expect(pressed.isConnected).toBe(true);

    release();
    expect(forwardClickBelow).toHaveBeenCalledTimes(1);
  });

  it("forwards a plain click on a token that was not hovered", async () => {
    const user = userEvent.setup();
    renderToken();

    await user.click(token());

    expect(forwardClickBelow).toHaveBeenCalledTimes(1);
    expect(screen.queryByText(RULE_TEXT)).toBeNull();
  });

  it("opens nothing on a fast pass that leaves during the first hover", () => {
    vi.useFakeTimers();
    renderToken();

    // The node under the pointer when it enters. Arming used to remount it, so a
    // leave dispatched to this node (the only one the pointer ever touched) was
    // lost with the node and the pending timer opened the card anyway (T-0872).
    const entered = token();
    fireEvent.mouseOver(entered);

    // The span must survive arming: it is the node a later leave is delivered to.
    expect(entered.isConnected).toBe(true);
    expect(token()).toBe(entered);

    // The pointer leaves well before the 500 ms delay elapses.
    fireEvent.mouseLeave(entered);
    act(() => {
      vi.advanceTimersByTime(1_200);
    });

    expect(screen.queryByText(RULE_TEXT)).toBeNull();
  });

  it("closes the rule card when the pointer leaves after a normal hover", () => {
    vi.useFakeTimers();
    renderToken();

    fireEvent.mouseOver(token());
    act(() => {
      vi.advanceTimersByTime(500);
    });
    expect(screen.getByText(RULE_TEXT)).toBeInTheDocument();

    fireEvent.mouseLeave(token());
    expect(screen.queryByText(RULE_TEXT)).toBeNull();

    // Nothing reopens it afterwards.
    act(() => {
      vi.advanceTimersByTime(1_200);
    });
    expect(screen.queryByText(RULE_TEXT)).toBeNull();
  });

  it("clears the hover timer when unmounted during the delay", () => {
    vi.useFakeTimers();
    const { unmount } = render(<Token tokenId="frontier" x={0} y={0} zIndex={1} />);

    fireEvent.mouseOver(token());
    // The 500 ms timer is pending; unmounting must clear it, not fire it on a dead component.
    expect(vi.getTimerCount()).toBe(1);

    unmount();
    expect(vi.getTimerCount()).toBe(0);

    act(() => {
      vi.advanceTimersByTime(1_200);
    });
    expect(screen.queryByText(RULE_TEXT)).toBeNull();
  });

  it("opens the rule card on hover after the delay", () => {
    vi.useFakeTimers();
    renderToken();

    fireEvent.mouseOver(token());
    expect(screen.queryByText(RULE_TEXT)).toBeNull();

    act(() => {
      vi.advanceTimersByTime(500);
    });

    expect(screen.getByText(RULE_TEXT)).toBeInTheDocument();
  });

  it("the rule card never takes the pointer from its token (nothing to click)", () => {
    vi.useFakeTimers();
    renderToken();

    fireEvent.mouseOver(token());
    act(() => {
      vi.advanceTimersByTime(500);
    });

    const card = screen.getByText(RULE_TEXT);
    const popup = card.closest('[role="dialog"]');
    expect(popup).not.toBeNull();
    expect((popup as HTMLElement).style.pointerEvents).toBe("none");
    const positioner = popup?.parentElement ?? null;
    expect(positioner).not.toBeNull();
    expect(positioner!.style.pointerEvents).toBe("none");
    // The pointer stays on the token, so the card stays until the pointer really leaves it.
    expect(token()).toBeInTheDocument();
    fireEvent.mouseLeave(token());
    expect(screen.queryByText(RULE_TEXT)).toBeNull();
  });
});
