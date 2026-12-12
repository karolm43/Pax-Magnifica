import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { useRef } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { buttonClass } from "@/ds";
import { MORE_BELOW_MIN_STEP, MORE_BELOW_SLACK, MoreBelowCue, useMoreBelow } from ".";

/**
 * The shared "More below" cue (T-0436 battle centre, T-0437 agenda card): one hook decides when a
 * scrolling box has content below its visible part, one ds button scrolls it on.
 */
const tokens = readFileSync(resolve(__dirname, "../../../ds/tokens.css"), "utf8");

let scrollTop = 0;
let scrollHeight = 0;
const CLIENT = 200;

function geometry() {
  const proto = HTMLElement.prototype;
  vi.spyOn(proto, "scrollHeight", "get").mockImplementation(() => scrollHeight);
  vi.spyOn(proto, "clientHeight", "get").mockReturnValue(CLIENT);
  vi.spyOn(proto, "scrollTop", "get").mockImplementation(() => scrollTop);
  vi.spyOn(proto, "scrollTop", "set").mockImplementation((value: number) => {
    scrollTop = value;
  });
}

function Box() {
  const ref = useRef<HTMLDivElement | null>(null);
  const [more, scrollOn] = useMoreBelow(ref);
  return (
    <div>
      <div ref={ref} role="region" aria-label="Box" />
      {more ? <MoreBelowCue onClick={scrollOn} /> : null}
    </div>
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  scrollTop = 0;
});

describe("useMoreBelow + MoreBelowCue", () => {
  it("shows the cue only while more than the slack is hidden below", () => {
    geometry();
    scrollHeight = CLIENT + MORE_BELOW_SLACK;
    const { unmount } = render(<Box />);
    expect(screen.queryByRole("button", { name: "More below" })).toBeNull();
    unmount();

    scrollHeight = CLIENT + MORE_BELOW_SLACK + 1;
    render(<Box />);
    expect(screen.getByRole("button", { name: "More below" })).toBeTruthy();
  });

  it("scrolls 70 % of the box, at least the minimum step, and drops the cue at the end", () => {
    geometry();
    scrollHeight = 1000;
    render(<Box />);
    // jsdom has no element scrollBy: the hook falls back to scrollTop.
    fireEvent.click(screen.getByRole("button", { name: "More below" }));
    expect(scrollTop).toBe(Math.max(MORE_BELOW_MIN_STEP, CLIENT * 0.7));
    scrollTop = scrollHeight - CLIENT;
    fireEvent.scroll(screen.getByRole("region", { name: "Box" }));
    expect(screen.queryByRole("button", { name: "More below" })).toBeNull();
  });

  it("draws the ds small button, at least 24 px tall", () => {
    render(<MoreBelowCue onClick={() => {}} />);
    const button = screen.getByRole("button", { name: "More below" });
    for (const cls of buttonClass("default", "sm").split(" ")) {
      expect(button.classList.contains(cls), cls).toBe(true);
    }
    const height = /--ds-btn-h-sm:\s*(\d+)px/.exec(tokens);
    expect(Number(height?.[1])).toBeGreaterThanOrEqual(24);
  });
});
