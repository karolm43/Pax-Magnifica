import { act, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { BattleSignatureFx, BATTLE_MARKS } from "./BattleSignatureFx";
import { useBattleSignatureFx } from "./battleSignatureStore";

/**
 * In-battle signatures (RULES.md 64.5, F2) are drawn by the battle window over its own field.
 * The recipes live in `signatureFx.ts`; this test proves each mark paints and lands on the
 * right panel.
 */
function play(
  mark: (typeof BATTLE_MARKS)[number],
  faction: string | null,
  anchor: "self" | "foe" | "center",
) {
  act(() =>
    useBattleSignatureFx.getState().play({
      component: "abilities:test",
      recipe: { battle: { anchor }, mark, ms: 1200 },
      faction,
      color: "red",
    }),
  );
}

afterEach(() => act(() => useBattleSignatureFx.getState().stop()));

describe("BattleSignatureFx", () => {
  it.each(BATTLE_MARKS)("%s draws inside the battle field", (mark) => {
    play(mark, "mentak", "self");
    const { container } = render(
      <BattleSignatureFx attackerFaction="mentak" defenderFaction="sol" />,
    );
    const layer = container.querySelector(`[data-mark="${mark}"]`);
    expect(layer).not.toBeNull();
    expect(layer!.querySelectorAll("path, circle, rect, line, ellipse").length).toBeGreaterThan(2);
  });

  it("anchors the mark to the owner's panel, the opponent's, or the middle", () => {
    play("ambush", "mentak", "self");
    const mine = render(<BattleSignatureFx attackerFaction="mentak" defenderFaction="sol" />);
    expect(mine.container.querySelector("[data-mark]")!.getAttribute("data-side")).toBe("left");

    play("exotrireme", "mentak", "foe");
    expect(mine.container.querySelector("[data-mark]")!.getAttribute("data-side")).toBe("right");

    play("munitions", "argent", "self");
    expect(mine.container.querySelector("[data-mark]")!.getAttribute("data-side")).toBe("center");
  });

  it("renders nothing without a run", () => {
    const { container } = render(
      <BattleSignatureFx attackerFaction="mentak" defenderFaction="sol" />,
    );
    expect(container.querySelector("[data-mark]")).toBeNull();
  });
});
