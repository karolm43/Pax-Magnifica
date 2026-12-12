import { afterEach, describe, expect, it } from "vitest";
import type { FactionColorMap } from "@/entities/game/types";
import { getPromissoryNoteData } from "./promissoryNotes";
import { setVariantData } from "./variantData";

// FAN-AGENDAS: w grze Absol backend rozdaje `absol_<kolor>_ps` zamiast `<kolor>_ps`.
// Notki Absol nie ma w oficjalnych danych frontu — jej wpis przychodzi z `/variant-data`.
const colors = { red: { faction: "sol" } } as unknown as FactionColorMap;

afterEach(() => setVariantData(null));

describe("getPromissoryNoteData", () => {
  it("rozpoznaje Political Secret danego koloru (nazwa bez modu)", () => {
    setVariantData({
      variants: ["absol"],
      badges: {},
      entries: {
        promissory_notes: {
          "absol_<color>_ps": {
            alias: "absol_<color>_ps",
            name: "Political Secret",
            playArea: false,
            source: "absol",
            text: "x",
            homebrewReplacesID: "<color>_ps",
          },
        },
      },
      decks: {},
    });
    const data = getPromissoryNoteData("absol_red_ps", colors);
    expect(data?.noteData.name).toBe("Political Secret");
    expect(data?.noteData.source).toBe("absol");
    expect(data?.faction).toBe("sol");
    expect(data?.color).toBe("red");
  });

  it("oficjalny Political Secret dalej działa", () => {
    const data = getPromissoryNoteData("red_ps", colors);
    expect(data?.noteData.alias).toBe("<color>_ps");
    expect(data?.faction).toBe("sol");
  });
});
