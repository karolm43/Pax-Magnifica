import { beforeEach, describe, expect, it } from "vitest";
import {
  clearUiAudition,
  getUiAudition,
  groupUiFiles,
  levelGain,
  setUiAudition,
} from "./uiSoundFiles";
import { UI_SOUNDS } from "./uiSynthRecipes";

describe("groupUiFiles", () => {
  it("groups role files and numbered variants by role", () => {
    const grouped = groupUiFiles(["click.ogg", "click-1.ogg", "click-2.ogg", "hover.ogg"]);
    expect(grouped.get("click")).toEqual(["click.ogg", "click-1.ogg", "click-2.ogg"]);
    expect(grouped.get("hover")).toEqual(["hover.ogg"]);
    expect(grouped.get("turn")).toBeUndefined();
  });

  it("recognises every role in UI_SOUNDS (derived, not a duplicated list)", () => {
    for (const { name } of UI_SOUNDS) {
      expect(groupUiFiles([`${name}.ogg`, `${name}-2.ogg`]).get(name)).toEqual([
        `${name}.ogg`,
        `${name}-2.ogg`,
      ]);
    }
  });

  it("ignores unknown names like LICENSES.md and non-role stems", () => {
    const grouped = groupUiFiles(["LICENSES.md", "README.txt", "whoosh-1.ogg", "click2.ogg"]);
    expect(grouped.size).toBe(0);
  });
});

describe("levelGain", () => {
  it("is 1 at the candidate level and 10^(-7/20) for hover (-34 vs -27 LUFS)", () => {
    expect(levelGain("click")).toBe(1);
    expect(levelGain("hover")).toBeCloseTo(10 ** (-7 / 20), 12);
    expect(levelGain("turn")).toBeGreaterThan(1);
  });
});

describe("ui audition store", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("round-trips per-role candidate paths in DEV and clears them", () => {
    expect(import.meta.env.DEV).toBe(true);
    expect(getUiAudition()).toEqual({});
    setUiAudition("click", ["kenney-ui-audio/click1.ogg"]);
    setUiAudition("hover", ["foleykit-ui/hover.ogg", "foleykit-ui/hover-2.ogg"]);
    expect(getUiAudition()).toEqual({
      click: ["kenney-ui-audio/click1.ogg"],
      hover: ["foleykit-ui/hover.ogg", "foleykit-ui/hover-2.ogg"],
    });
    setUiAudition("click", []);
    expect(getUiAudition()).toEqual({
      hover: ["foleykit-ui/hover.ogg", "foleykit-ui/hover-2.ogg"],
    });
    clearUiAudition();
    expect(getUiAudition()).toEqual({});
  });

  it("ignores malformed stored data", () => {
    localStorage.setItem("audio.uiAudition", "not json");
    expect(getUiAudition()).toEqual({});
    localStorage.setItem(
      "audio.uiAudition",
      JSON.stringify({ bogus: ["x.ogg"], click: "nope", hover: [42, "ok.ogg"] }),
    );
    expect(getUiAudition()).toEqual({ hover: ["ok.ogg"] });
  });
});
