import { act, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { playBattleSound } from "@/domains/battle/battleSound";
import { WarSunGates, type GateEffect } from "./WarSunGates";

vi.mock("@/domains/battle/battleSound", () => ({
  playBattleSound: vi.fn(),
  preloadBattleSounds: vi.fn(),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [
      { faction: "muaat", unitsOwned: ["muaat_warsun"] },
      { faction: "sol", unitsOwned: ["warsun"] },
    ],
  }),
}));

const gates = (faction: string): GateEffect[] => [
  { kind: "gateIn", x: 10, y: 20, delayMs: 700, durationMs: 1550, faction },
  { kind: "gateOut", x: 300, y: 20, delayMs: 2050, durationMs: 1600, faction },
];

describe("WarSunGates", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.mocked(playBattleSound).mockClear();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("opens both gates where the flight plan says", () => {
    const { container } = render(<WarSunGates effects={gates("sol")} replayKey={1} />);
    const drawn = [...container.querySelectorAll<HTMLElement>("[data-gate]")];
    expect(drawn.map((gate) => gate.dataset.gate)).toEqual(["gateIn", "gateOut"]);
    expect(drawn[1].style.left).toBe("300px");
    expect(drawn[1].style.getPropertyValue("--gate-delay")).toBe("2050ms");
    expect(container.querySelector("[data-proto]")).toBeNull();
  });

  it("burns for the Prototype War Sun", () => {
    const { container } = render(<WarSunGates effects={gates("muaat")} replayKey={1} />);
    expect(container.querySelectorAll("[data-proto]")).toHaveLength(2);
  });

  it("sounds once per move, when the first gate opens", () => {
    const { rerender } = render(<WarSunGates effects={gates("sol")} replayKey={1} />);
    // The plan is rebuilt whenever the map data refreshes: no second sound.
    rerender(<WarSunGates effects={gates("sol")} replayKey={1} />);
    act(() => void vi.advanceTimersByTime(699));
    expect(playBattleSound).not.toHaveBeenCalled();
    act(() => void vi.advanceTimersByTime(5000));
    expect(playBattleSound).toHaveBeenCalledTimes(1);
    expect(vi.mocked(playBattleSound).mock.calls[0][0]).toBe("warSunEnter");
  });

  it("stays silent when the move is skipped or undone first, and without a war sun", () => {
    const { rerender } = render(<WarSunGates effects={gates("sol")} replayKey={1} />);
    rerender(<WarSunGates effects={[]} replayKey={1} />);
    act(() => void vi.advanceTimersByTime(5000));
    expect(playBattleSound).not.toHaveBeenCalled();
  });
});
