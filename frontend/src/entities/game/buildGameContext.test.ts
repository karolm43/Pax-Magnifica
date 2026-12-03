import { describe, expect, it } from "vitest";
import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { strategyCardIds } from "./buildGameContext";

const card = (initiative: number, id: string) => ({
  initiative,
  id,
  name: id,
  picked: false,
  played: false,
  exhausted: false,
  tradeGoods: 0,
  pickedByFaction: null,
});

describe("strategyCardIds", () => {
  it("points an initiative at the printing the server has in the game", () => {
    const ids = strategyCardIds([card(4, "te4construction"), card(6, "te6warfare")]);
    const construction = getStrategyCardByInitiative(4, ids);
    expect(construction?.id).toBe("te4construction");
    expect(construction?.imageURL).toBe("/strat_cards/te_4.png");
    expect(getStrategyCardByInitiative(6, ids)?.id).toBe("te6warfare");
  });

  it("follows a game without Thunder's Edge", () => {
    const ids = strategyCardIds([card(4, "pok4construction")]);
    expect(getStrategyCardByInitiative(4, ids)?.id).toBe("pok4construction");
  });

  it("is empty without cards", () => {
    expect(strategyCardIds(undefined)).toEqual({});
  });
});
