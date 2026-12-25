import { act, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BattleSignatureFx, BATTLE_MARKS } from "./BattleSignatureFx";
import { useBattleSignatureFx } from "./battleSignatureStore";
import { SIGNATURE_FX } from "@/domains/game-shell/components/KeyMoments/signatureFx";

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
  it("restarts the glyph on consecutive repairs without an intervening render", () => {
    vi.useFakeTimers();
    try {
      play("refit", "naaz", "self");
      const { container } = render(<BattleSignatureFx attackerFaction="naaz" defenderFaction="sol" />);
      const glyph = () => container.querySelector('[data-sig="refit"]');
      const first = glyph();
      expect(first).toBeInTheDocument();
      vi.advanceTimersByTime(1200);
      play("refit", "naaz", "self");
      expect(glyph()).toBeInTheDocument();
      expect(glyph()).not.toBe(first);
    } finally {
      vi.useRealTimers();
    }
  });

  it("Edict takes the defeated player's token, not Mahact's", () => {
    play("edict", "mahact", "foe", { victim: { faction: "sol", color: "blue" } });
    const { container } = render(<BattleSignatureFx attackerFaction="mahact" defenderFaction="sol" />);
    expect(container.querySelector("image")?.getAttribute("href")).toContain("command_blu.webp");
  });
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

  it("Watcher (T-0135): the wing closes over the card on the Empyrean's own panel, either side", () => {
    const watcher = SIGNATURE_FX["units:empyrean_mech"].battle!;
    const at = (attacker: string, defender: string) => {
      act(() =>
        useBattleSignatureFx.getState().play({
          component: "units:empyrean_mech",
          recipe: watcher,
          faction: "empyrean",
          color: "purple",
        }),
      );
      const { container, unmount } = render(
        <BattleSignatureFx attackerFaction={attacker} defenderFaction={defender} />,
      );
      const layer = container.querySelector('[data-mark="watcher"]')!;
      const glyph = layer.querySelector("[data-sig]")!;
      const out = {
        side: layer.getAttribute("data-side"),
        flipped: (glyph.getAttribute("transform") ?? "").startsWith("scale(-"),
        wing: glyph.querySelectorAll('[data-part="wing"]').length,
        mech: glyph.querySelector('[data-part="watcher"] [data-unit="mf"]') !== null,
      };
      unmount();
      return out;
    };
    // The wing always spreads from the Empyrean's side towards the middle of the field.
    expect(at("empyrean", "sol")).toEqual({ side: "left", flipped: false, wing: 1, mech: true });
    expect(at("sol", "empyrean")).toEqual({ side: "right", flipped: true, wing: 1, mech: true });
  });

  it("renders nothing without a run", () => {
    const { container } = render(
      <BattleSignatureFx attackerFaction="mentak" defenderFaction="sol" />,
    );
    expect(container.querySelector("[data-mark]")).toBeNull();
  });
});
