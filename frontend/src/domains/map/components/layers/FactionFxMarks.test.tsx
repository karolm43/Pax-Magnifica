import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ENCORE_BOARD_FX, type EncoreMark, type HeroFxRun } from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import type { Tile } from "@/entities/game/types";
import { FactionFxMarks } from "./FactionFxMarks";

const targets = ["101", "302"].map((position, i) => ({
  position, systemId: "26", properties: { x: 400 * i, y: 0 }, planets: { meer: {} },
})) as unknown as Tile[];

function draw(mark: EncoreMark, data: Partial<HeroFxRun> = {}) {
  const run = {
    id: 1, heroId: mark, recipe: ENCORE_BOARD_FX[mark], faction: "ralnel", color: "red",
    units: [{ planet: null, units: { cruiser: 1, destroyer: 1 } }], ...data,
  };
  return render(<svg aria-hidden><FactionFxMarks mark={mark} run={run} targets={targets} /></svg>).container;
}

describe("wordless faction outcomes", () => {
  it.each(Object.keys(ENCORE_BOARD_FX) as EncoreMark[])("%s has no stage copy", mark => {
    const scene = draw(mark);
    expect(scene.querySelector("text, tspan")).toBeNull();
    expect(scene.textContent?.trim()).toBe("");
  });

  it("bounds casualty sprites without letting a large stack hide the other unit types", () => {
    const fleet = draw("sundered", {
      units: [], lost: { fighter: 100, carrier: 1 }, victim: { color: "blue", faction: "sol" },
    });
    expect(fleet.querySelectorAll("[data-unit]")).toHaveLength(16); // eight hulls plus their ghosts
    expect(fleet.querySelectorAll("[data-unit=cv]")).toHaveLength(2);
    const garrison = draw("seethe", { units: [{ planet: "meer", units: { infantry: 100, pds: 1 } }] });
    expect(garrison.querySelectorAll("[data-unit]")).toHaveLength(8);
    expect(garrison.querySelectorAll("[data-unit=pd]")).toHaveLength(1);
  });

  it("uses the chosen Nanomachines outcome, never a placeholder battery or a card face", () => {
    const pds = draw("nanomachines", { detail: "places 1 PDS on Meer" });
    expect(pds.querySelector("[data-unit=pd]")).not.toBeNull();
    const repair = draw("nanomachines", { detail: "repair", units: [
      { position: "101", planet: "meer", units: { mech: 1 } },
      { position: "302", planet: null, units: { dreadnought: 1 } },
    ] });
    expect(repair.querySelector("[data-unit=pd]")).toBeNull();
    expect(repair.querySelector("[data-unit=mf]")).not.toBeNull();
    expect(repair.querySelector("[data-unit=dn]")).not.toBeNull();
    const cards = draw("nanomachines", { detail: "cards" });
    expect(cards.querySelector("[data-unit]")).toBeNull();
    expect(cards.querySelectorAll('image[href$="cardback_action.jpg"]')).toHaveLength(2);
  });

  it.each([["payment", 0], ["research", 1], ["both", 2]] as const)(
    "Visionaria: %s yields %i crystal plates", (detail, count) => {
      expect(draw("visionaria", { detail }).querySelectorAll("[data-crystal]")).toHaveLength(count);
    },
  );
});
