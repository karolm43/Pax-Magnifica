/**
 * What the two scene watchers tell the notice at the top (T-0908): a table roll only once its dice
 * have landed, and that a relic scene is on its way or playing.
 */
import { StrictMode } from "react";
import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RelicRevealWatcher } from "@/domains/relics/RelicRevealWatcher";
import { useDiceGate } from "./diceGate";
import { useTableRollNews } from "./tableRolls";
import { TableRollWatcher } from "./TableRollWatcher";

let state: Record<string, unknown> | undefined = {};
vi.mock("react-router-dom", () => ({ useParams: () => ({}) }));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: state }) }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => undefined }));
vi.mock("@/domains/invasion/invasionUi", () => ({ usePlayerLook: () => () => ({ name: "Ann", rgb: "1, 2, 3" }) }));
vi.mock("@/shared/audio/uiSounds", () => ({ playUi: () => undefined }));
vi.mock("@/domains/relics/RelicRevealScene", () => ({ RelicRevealScene: () => null }));
vi.mock("./diceStage", () => ({
  useDiceStage: (pick: (s: unknown) => unknown) => pick({ throwDice: () => ({ pauseMs: 1000 }) }),
}));

const roll = (seq: number) => ({ seq, playerId: "p1", label: "Roll", summary: `${seq}`, dice: [seq] });
const pass = (ms: number) => act(() => void vi.advanceTimersByTime(ms));

beforeEach(() => {
  vi.useFakeTimers();
  state = {};
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("news of the scene watchers", () => {
  // StrictMode (`npm run dev`) mounts, cleans up and mounts again: nothing may be lost or told twice.
  it.each([
    ["state there at the mount", { tableRolls: [] }],
    ["state still loading", undefined],
  ])("a roll is news once its dice have landed; the next one of the same throw is still rolling (%s)", (_, before) => {
    const watcher = () => <StrictMode><TableRollWatcher /></StrictMode>;
    state = before;
    const { rerender } = render(watcher());
    state = { tableRolls: [] };
    rerender(watcher());
    state = { tableRolls: [roll(1), roll(2)] };
    rerender(watcher());
    pass(900);
    expect(useTableRollNews.getState()).toEqual({ landed: [], rolling: true });
    pass(200);
    expect(useTableRollNews.getState()).toEqual({ landed: [roll(1)], rolling: true });
    pass(3000);
    expect(useTableRollNews.getState()).toEqual({ landed: [roll(1), roll(2)], rolling: false });
  });

  it("a revealed relic holds the notices from the reveal until its scene has closed", () => {
    const { rerender } = render(<RelicRevealWatcher />);
    expect(useDiceGate.getState().relic).toBe(false);
    state = { relicReveal: { seq: 1, playerId: "p1", relic: "x" } };
    rerender(<RelicRevealWatcher />);
    expect(useDiceGate.getState().relic).toBe(true);
    pass(1300);
    expect(useDiceGate.getState().relic).toBe(true);
    pass(16_000);
    expect(useDiceGate.getState().relic).toBe(false);
  });
});
