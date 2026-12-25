import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SmoothPopover } from "./SmoothPopover";

/*
 * T-0872 attempt 2: a dormant SmoothPopover must stay cheap. Hundreds sit closed on the map, so
 * mounting one must not schedule a state update, and a parent re-render must not detach/attach
 * the target ref (which would churn the anchor state on every re-render). The target node also
 * has to survive the dormant -> armed transition (the stuck-card fix).
 */
const refSpy = vi.fn();
let probeRenders = 0;

function Probe() {
  probeRenders += 1;
  return null;
}

function Harness({ opened = false }: { opened?: boolean }) {
  const [n, setN] = useState(0);
  return (
    <>
      <button type="button" onClick={() => setN((x) => x + 1)}>
        bump {n}
      </button>
      <SmoothPopover opened={opened} onChange={() => undefined}>
        <SmoothPopover.Target>
          <span ref={refSpy}>
            <Probe />
            target
          </span>
        </SmoothPopover.Target>
        <SmoothPopover.Dropdown>card</SmoothPopover.Dropdown>
      </SmoothPopover>
    </>
  );
}

describe("SmoothPopover dormant cost", () => {
  it("mounts without a state update and does not churn the target ref on re-renders", () => {
    refSpy.mockClear();
    probeRenders = 0;
    render(<Harness />);

    const node = screen.getByText("target");
    // Exactly one ref attach (with the node), never a detach: no anchor state update on mount,
    // and the probe rendered only for the mount render.
    expect(refSpy.mock.calls).toEqual([[node]]);
    expect(probeRenders).toBe(1);
    expect(screen.queryByText("card")).toBeNull();

    // Parent re-renders rebuild the children elements; a stable ref means no detach/attach.
    for (let i = 0; i < 3; i++) {
      fireEvent.click(screen.getByRole("button", { name: /^bump/ }));
    }
    expect(refSpy.mock.calls).toEqual([[node]]);
    // One probe render per parent render, no extra renders from anchor state.
    expect(probeRenders).toBe(4);
    expect(screen.getByText("target")).toBe(node);
  });

  it("keeps the same target node when it arms and opens", () => {
    refSpy.mockClear();
    const { rerender } = render(<Harness />);
    const node = screen.getByText("target");

    rerender(<Harness opened />);

    expect(screen.getByText("card")).toBeInTheDocument();
    // Same DOM node, still attached exactly once (no remount, no ref churn).
    expect(screen.getByText("target")).toBe(node);
    expect(refSpy.mock.calls).toEqual([[node]]);
  });

  it("positions absolute from the first frame and can pass the pointer through (T-0926)", () => {
    function Info() {
      return (
        <SmoothPopover opened onChange={() => undefined} passThrough>
          <SmoothPopover.Target>
            <button type="button">info</button>
          </SmoothPopover.Target>
          <SmoothPopover.Dropdown>card</SmoothPopover.Dropdown>
        </SmoothPopover>
      );
    }
    render(<Info />);
    const card = screen.getByText("card");
    const popup = card.closest('[role="dialog"]');
    expect(popup).not.toBeNull();
    expect((popup as HTMLElement).style.pointerEvents).toBe("none");
    const positioner = popup?.parentElement ?? null;
    expect(positioner).not.toBeNull();
    expect(positioner!.style.position).toBe("absolute");
    expect(positioner!.style.pointerEvents).toBe("none");
  });
});
