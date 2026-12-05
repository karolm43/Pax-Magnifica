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
  extra: {
    units?: Record<string, number> | null;
    lost?: Record<string, number> | null;
    victim?: { faction: string | null; color: string | null } | null;
  } = {},
) {
  act(() =>
    useBattleSignatureFx.getState().play({
      component: "abilities:test",
      recipe: { battle: { anchor }, mark, ms: 1200 },
      faction,
      color: "red",
      ...extra,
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

  it("Indoctrination draws the Yin unit the note names and the rival's sprite in the victim's colour", () => {
    play("indoctrinate", "yin", "foe", {
      units: { mech: 1 },
      victim: { faction: "sol", color: "red" },
    });
    const { container } = render(
      <BattleSignatureFx attackerFaction="yin" defenderFaction="sol" />,
    );
    expect(container.querySelector('[data-unit="mf"]')).not.toBeNull();
    expect(container.querySelector('[data-part="rival"] [role="img"][aria-label="sol gf"]')).not.toBeNull();
  });

  it("Exotrireme II draws the enemy ships the note destroyed in the victim's colour", () => {
    play("exotrireme", "sardakk", "foe", {
      lost: { cruiser: 1, destroyer: 1 },
      victim: { faction: "sol", color: "blue" },
    });
    const { container } = render(
      <BattleSignatureFx attackerFaction="sardakk" defenderFaction="sol" />,
    );
    const pieces = [...container.querySelectorAll("[data-unit]")];
    expect(pieces.map((el) => el.getAttribute("data-unit"))).toEqual(["ca", "dd"]);
    const sprite = pieces[0].querySelector<HTMLElement>('[role="img"]')!;
    expect(sprite.getAttribute("aria-label")).toBe("sol ca");
    expect(sprite.style.backgroundImage).toContain("blu");
    // An old entry without `lost` keeps the plain silhouette.
    play("exotrireme", "sardakk", "foe", { victim: { faction: "sol", color: "blue" } });
    const old = render(<BattleSignatureFx attackerFaction="sardakk" defenderFaction="sol" />);
    expect(old.container.querySelectorAll("[data-unit]")).toHaveLength(0);
  });

  it("renders nothing without a run", () => {
    const { container } = render(
      <BattleSignatureFx attackerFaction="mentak" defenderFaction="sol" />,
    );
    expect(container.querySelector("[data-mark]")).toBeNull();
  });
});
