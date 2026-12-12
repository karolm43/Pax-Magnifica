import { describe, expect, it } from "vitest";
import type { TilePlanet } from "@/entities/game/types";
import { buildPlanetCardModel } from "./planetCardModel";

function tile(overrides: Partial<TilePlanet> = {}): TilePlanet {
  return {
    controlledBy: null,
    commodities: null,
    planetaryShield: false,
    tokens: [],
    attachments: [],
    actionCards: [],
    unitsByFaction: {} as TilePlanet["unitsByFaction"],
    techSpecialties: [],
    exhausted: false,
    ...overrides,
  };
}

describe("buildPlanetCardModel", () => {
  it("nieznana planeta nie ma modelu", () => {
    expect(buildPlanetCardModel("nie-ma-takiej-planety")).toBeNull();
  });

  it("dodaje premie z attachmentów do wartości i pokazuje deltę", () => {
    const model = buildPlanetCardModel("faunus", {
      tile: tile({ attachments: ["bioticstat"] }),
    });

    expect(model?.baseResources).toBe(1);
    expect(model?.baseInfluence).toBe(3);
    expect(model?.resourcesBonus).toBe(1);
    expect(model?.influenceBonus).toBe(1);
    expect(model?.resources).toBe(2);
    expect(model?.influence).toBe(4);
  });

  it("attachment ze specjalnością, którą planeta już ma, daje +1/+1 zamiast skipu", () => {
    const model = buildPlanetCardModel("faunus", {
      tile: tile({ attachments: ["biotic"] }),
    });

    expect(model?.techSpecialties).toEqual(["BIOTIC"]);
    expect(model?.resources).toBe(2);
    expect(model?.influence).toBe(4);
  });

  it("liczby policzone przez serwer wygrywają z sumą klienta", () => {
    const model = buildPlanetCardModel("faunus", {
      tile: tile({ resources: 5, influence: 6 }),
    });

    expect(model?.resources).toBe(5);
    expect(model?.influence).toBe(6);
  });

  it("typ efektywny bierze planetTypes, gdy brak pojedynczego planetType", () => {
    const model = buildPlanetCardModel("avernus");

    expect(model?.planetType).toBe("HAZARDOUS");
    expect(model?.typeLabel).toBe("Hazardous");
    expect(model?.traits).toEqual(["hazardous"]);
    expect(model?.isLegendary).toBe(true);
    expect(model?.hasLegendaryAbility).toBe(true);
  });

  it("ekran może nadpisać stan wyczerpania z kafelka", () => {
    expect(
      buildPlanetCardModel("faunus", { isExhausted: true })?.isExhausted,
    ).toBe(true);
    expect(buildPlanetCardModel("faunus")?.isExhausted).toBe(false);
  });

  it("właściciela czyta z kafelka", () => {
    const model = buildPlanetCardModel("faunus", {
      tile: tile({ controlledBy: "arborec" }),
    });
    expect(model?.controlledBy).toBe("arborec");
  });
});
