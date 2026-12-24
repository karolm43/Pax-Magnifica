import { describe, expect, it } from "vitest";
import { MAIN_TAB_CONFIGS } from "@/domains/game-shell/components/mainTabs";
import { mainTabOf } from "./mainTabStore";

describe("mainTabOf (T-0880)", () => {
  it("leads the old General page to Objectives and keeps every page of today", () => {
    expect(mainTabOf("general")).toBe("objectives");
    const pages = MAIN_TAB_CONFIGS.map((tab) => tab.value);
    expect(pages).toEqual(["map", "objectives", "player", "players"]);
    expect(pages.map(mainTabOf)).toEqual(pages);
  });
});
