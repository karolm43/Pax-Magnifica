import { fireEvent, render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ESCAPE_PRIORITY, useEscapeLayer } from "./escapeLayer";

function Layer({
  priority,
  onEscape,
  enabled = true,
  pass = false,
}: {
  priority: number;
  onEscape: () => void;
  enabled?: boolean;
  pass?: boolean;
}) {
  useEscapeLayer(
    priority,
    () => {
      onEscape();
      return pass ? false : undefined;
    },
    enabled,
  );
  return null;
}

describe("useEscapeLayer", () => {
  it("only the topmost layer consumes Escape, even if the decision mounted first", () => {
    const decision = vi.fn();
    const menu = vi.fn();
    render(
      <>
        <Layer priority={ESCAPE_PRIORITY.decision} onEscape={decision} />
        <Layer priority={ESCAPE_PRIORITY.transient} onEscape={menu} />
      </>,
    );
    fireEvent.keyDown(window, { key: "Escape" });
    expect(menu).toHaveBeenCalledTimes(1);
    expect(decision).not.toHaveBeenCalled();
  });

  it("falls through to the layer below once the top layer is gone", () => {
    const decision = vi.fn();
    const menu = vi.fn();
    const view = render(
      <>
        <Layer priority={ESCAPE_PRIORITY.decision} onEscape={decision} />
        <Layer priority={ESCAPE_PRIORITY.transient} onEscape={menu} />
      </>,
    );
    view.rerender(
      <>
        <Layer priority={ESCAPE_PRIORITY.decision} onEscape={decision} />
        <Layer priority={ESCAPE_PRIORITY.transient} onEscape={menu} enabled={false} />
      </>,
    );
    fireEvent.keyDown(window, { key: "Escape" });
    expect(decision).toHaveBeenCalledTimes(1);
    expect(menu).not.toHaveBeenCalled();
  });

  it("a layer returning false passes the key down", () => {
    const decision = vi.fn();
    const top = vi.fn();
    render(
      <>
        <Layer priority={ESCAPE_PRIORITY.decision} onEscape={decision} />
        <Layer priority={ESCAPE_PRIORITY.hud} onEscape={top} pass />
      </>,
    );
    fireEvent.keyDown(window, { key: "Escape" });
    expect(top).toHaveBeenCalledTimes(1);
    expect(decision).toHaveBeenCalledTimes(1);
  });

  it("ignores other keys", () => {
    const onEscape = vi.fn();
    render(<Layer priority={1} onEscape={onEscape} />);
    fireEvent.keyDown(window, { key: "Enter" });
    expect(onEscape).not.toHaveBeenCalled();
  });
});
