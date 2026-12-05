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
});
