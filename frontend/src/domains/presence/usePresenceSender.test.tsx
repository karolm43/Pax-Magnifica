import { useRef } from "react";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { NetworkMe } from "@/domains/network/useNetworkMe";
import { TabActiveContext } from "@/hooks/useIsTabActive";
import { useSettingsStore } from "@/state/appStore";
import type { BoardGeometry } from "./boardPoint";
import { useHeldStore } from "./heldStore";
import { setPresenceSocket } from "./presenceStore";
import { SEND_MS, usePresenceSender } from "./usePresenceSender";

let me: Partial<NetworkMe>;
vi.mock("@/domains/network/useNetworkMe", () => ({ useNetworkMe: () => ({ data: me }) }));

const GEOMETRY: BoardGeometry = {
  tiles: [{ position: "000", x: 0, y: 0, width: 345, height: 299 }],
  pivot: { x: 172.5, y: 149.5 },
  turns: 0,
};

function Sender() {
  const layerRef = useRef<HTMLDivElement | null>(null);
  usePresenceSender(layerRef, GEOMETRY, 1, "sol");
  return <div ref={layerRef} />;
}

function Table({ tabActive = true }: { tabActive?: boolean }) {
  return (
    <TabActiveContext value={tabActive}>
      <div className="dragscroll" role="region" aria-label="table">
        <div role="region" aria-label="board">
          <Sender />
        </div>
        <div role="region" aria-label="player areas" />
      </div>
    </TabActiveContext>
  );
}

const send = vi.fn<(text: string) => void>();
const sent = () =>
  send.mock.calls.map(([text]) => JSON.parse(text) as { pointer: unknown; held: unknown });
const over = (name: string) => screen.getByRole("region", { name });
/** jsdom has no PointerEvent. */
const moveTo = (x: number, y: number, name = "board") =>
  fireEvent(
    over(name),
    new MouseEvent("pointermove", { bubbles: true, clientX: x, clientY: y }),
  );
const EMPTY = { type: "presence", pointer: null, held: [] };

describe("usePresenceSender", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    send.mockClear();
    me = { network: true, authenticated: true, player_id: "p1" };
    useSettingsStore.getState().updateSettings({ showMyHand: true });
    setPresenceSocket({ readyState: WebSocket.OPEN, send } as unknown as WebSocket);
  });

  afterEach(() => {
    cleanup();
    useHeldStore.getState().clearHeld();
    setPresenceSocket(null);
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("sends at most one message per 50 ms and always the last position", () => {
    render(<Table />);
    for (let x = 100; x <= 110; x++) moveTo(x, 100);
    expect(sent()).toEqual([
      { type: "presence", pointer: { tile: "000", x: -72.5, y: -49.5 }, held: [] },
    ]);
    vi.advanceTimersByTime(SEND_MS - 1);
    expect(send).toHaveBeenCalledTimes(1);
    vi.advanceTimersByTime(1);
    expect(send).toHaveBeenCalledTimes(2);
    expect(sent()[1].pointer).toEqual({ tile: "000", x: -62.5, y: -49.5 });
    // Nothing new, nothing sent.
    moveTo(110, 100);
    vi.advanceTimersByTime(1000);
    expect(send).toHaveBeenCalledTimes(2);
  });

  it("sends the player's own pieces as soon as they are in the hand", () => {
    render(<Table />);
    moveTo(100, 100);
    act(() => useHeldStore.getState().setHeld("sol", [{ kind: "unit", id: "cv", count: 2 }]));
    vi.advanceTimersByTime(SEND_MS);
    expect(sent()[1].held).toEqual([{ kind: "unit", id: "cv", count: 2 }]);
    // God-Mode can drag somebody else's units: the message could not say whose they are.
    act(() => useHeldStore.getState().setHeld("hacan", [{ kind: "unit", id: "ff", count: 1 }]));
    vi.advanceTimersByTime(SEND_MS);
    expect(sent()[2].held).toEqual([]);
  });

  it("sends a null pointer at once over anything that is not the map", () => {
    render(<Table />);
    moveTo(100, 100);
    moveTo(100, 900, "player areas");
    expect(sent()[1]).toEqual(EMPTY);
    moveTo(120, 900, "player areas");
    vi.advanceTimersByTime(1000);
    expect(send).toHaveBeenCalledTimes(2);
  });

  it("counts the empty table around the board as the map", () => {
    render(<Table />);
    moveTo(1000, 149.5, "table");
    expect(sent()[0].pointer).toEqual({ tile: null, x: 827.5, y: 0 });
  });

  it("takes the hand away when the window is hidden, left or another tab opens", () => {
    const { rerender } = render(<Table />);
    moveTo(100, 100);
    const visibility = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    fireEvent(document, new Event("visibilitychange"));
    expect(sent().at(-1)).toEqual(EMPTY);
    visibility.mockReturnValue("visible");

    vi.advanceTimersByTime(SEND_MS);
    moveTo(101, 100);
    fireEvent(document.documentElement, new Event("pointerleave"));
    expect(sent().at(-1)).toEqual(EMPTY);

    vi.advanceTimersByTime(SEND_MS);
    moveTo(102, 100);
    expect(sent().at(-1)).not.toEqual(EMPTY);
    rerender(<Table tabActive={false} />);
    expect(sent().at(-1)).toEqual(EMPTY);
    const calls = send.mock.calls.length;
    moveTo(103, 100);
    expect(send).toHaveBeenCalledTimes(calls);
  });

  it("stops when the player switches their hand off", () => {
    render(<Table />);
    moveTo(100, 100);
    act(() => useSettingsStore.getState().updateSettings({ showMyHand: false }));
    expect(sent().at(-1)).toEqual(EMPTY);
    moveTo(150, 100);
    vi.advanceTimersByTime(1000);
    expect(send).toHaveBeenCalledTimes(2);
  });

  it.each([
    ["a local game", { network: false, authenticated: true, player_id: "p1" }],
    ["a viewer without a seat", { network: true, authenticated: true, player_id: null }],
  ])("sends nothing in %s", (_name, identity) => {
    me = identity;
    render(<Table />);
    moveTo(100, 100);
    vi.advanceTimersByTime(1000);
    expect(send).not.toHaveBeenCalled();
  });
});
