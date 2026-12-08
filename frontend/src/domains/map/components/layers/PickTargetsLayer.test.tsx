import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Tile } from "@/entities/game/types";
import { useAppStore } from "@/state/appStore";
import { focusFirstPickTarget, PickTargetsLayer } from "./PickTargetsLayer";

function tile(position: string, systemId: string, x: number, y: number): Tile {
  return { position, systemId, planets: {}, properties: { x, y } } as unknown as Tile;
}

const tiles = [tile("101", "19", 0, 0), tile("102", "20", 200, 0), tile("103", "21", 400, 0)];

afterEach(() => {
  act(() => useAppStore.setState({ mapPicks: [], mapPick: null }));
});

describe("PickTargetsLayer", () => {
  it("renders nothing without an active pick", () => {
    render(<PickTargetsLayer tiles={tiles} />);
    expect(screen.queryByRole("group", { name: "Map pick targets" })).toBeNull();
  });

  it("a still outline is not a keyboard pick target", () => {
    act(() =>
      useAppStore.getState().putMapPick("hyperlane", {
        systems: ["101", "103"],
        planets: [],
        onPick: vi.fn(),
        still: true,
      }),
    );
    render(<PickTargetsLayer tiles={tiles} />);
    expect(screen.queryByRole("group", { name: "Map pick targets" })).toBeNull();
    expect(screen.queryAllByRole("button", { name: /^Pick / })).toHaveLength(0);
    let focused = true;
    act(() => {
      focused = focusFirstPickTarget();
    });
    expect(focused).toBe(false);
  });

  it("exposes real buttons, one tab stop, arrow keys, Enter picks, live progress", async () => {
    const user = userEvent.setup();
    const onPick = vi.fn();
    act(() =>
      useAppStore
        .getState()
        .putMapPick("test", { systems: ["101", "103"], planets: [], onPick }),
    );
    render(<PickTargetsLayer tiles={tiles} />);

    const buttons = screen.getAllByRole("button", { name: /^Pick / });
    expect(buttons).toHaveLength(2);
    expect(buttons.filter((b) => b.getAttribute("tabindex") === "0")).toHaveLength(1);

    let focused = false;
    act(() => {
      focused = focusFirstPickTarget();
    });
    expect(focused).toBe(true);
    expect(buttons[0]).toHaveFocus();
    expect(screen.getByRole("status")).toHaveTextContent("Target 1 of 2");

    await user.keyboard("{ArrowRight}");
    expect(buttons[1]).toHaveFocus();
    expect(screen.getByRole("status")).toHaveTextContent("Target 2 of 2");

    await user.keyboard("{Enter}");
    expect(onPick).toHaveBeenCalledWith("103", "system");
  });
});
