import { describe, expect, it } from "vitest";
import {
  homePlanetArt,
  loreQuote,
  parseDossier,
  secondQuote,
  spotlightSeconds,
  splitQuote,
} from "./introDossier";

// Creuss strings from assets/data/factions/base.json.
const CREUSS_QUOTES = [
  '"We do not mean to offend the honored ambassador. We mean only to imply that should his ship attempt to pass through the gate, it will not return." - Emissary Taivra',
  "Historically, many renowned adventurers have expressed interest in exploring Shaleri space. Historically, those people died shortly thereafter under questionable circumstances.",
];
const CREUSS_INFORMATION =
  "Shaleri Passage\nPopulation: Unknown\nGovernment: Unknown\nLeadership: Unknown\nDisposition: Enigmatic\nTendencies: Expansionist";
// Keleres strings from assets/data/factions/keleres.json.
const KELERES_QUOTES = [
  '"Our duty is to protect the billions of people in our galaxy, not the few hundred in these Council Chambers." - Tribunii Harka Leeds',
  "The old Imperial Intelligence HQ in Mecatol City serves as both a temporary base for the Keleres as well as the site of its future home—the Custodia Vigilia—which is currently undergoing a lengthy and expensive construction process.",
];
const KELERES_INFORMATION =
  "Imperial Intelligence HQ\nLocation: Mecatol City\nLeadership: The Tribunii\nAgents: Classified\nSupport Staff: ~5000\nOngoing Ops: Classified";

describe("introDossier splitQuote", () => {
  it("splits the Creuss quote pair (author on the first, text only on the second)", () => {
    expect(splitQuote(CREUSS_QUOTES[0])).toEqual({
      text: "We do not mean to offend the honored ambassador. We mean only to imply that should his ship attempt to pass through the gate, it will not return.",
      author: "Emissary Taivra",
    });
    expect(splitQuote(CREUSS_QUOTES[1])).toEqual({
      text: CREUSS_QUOTES[1],
      author: null,
    });
  });

  it("accepts en dash and em dash author separators", () => {
    expect(splitQuote('"En dash line" – An Author')).toEqual({
      text: "En dash line",
      author: "An Author",
    });
    expect(splitQuote('"Em dash line" — Another Author')).toEqual({
      text: "Em dash line",
      author: "Another Author",
    });
  });

  it("keeps internal dashes in an unauthored quote", () => {
    expect(splitQuote(KELERES_QUOTES[1])).toEqual({
      text: KELERES_QUOTES[1],
      author: null,
    });
  });

  it("handles empty input", () => {
    expect(splitQuote("")).toEqual({ text: "", author: null });
  });
});

describe("introDossier secondQuote", () => {
  it("skips the lore quote even when quoted typographically and returns the next entry", () => {
    const lore =
      "“We do not mean to offend the honored ambassador. We mean only to imply that should his ship attempt to pass through the gate, it will not return.”";
    expect(secondQuote(lore, CREUSS_QUOTES)).toEqual({
      text: CREUSS_QUOTES[1],
      author: null,
    });
  });

  it("skips the lore quote when it differs from the asset quote only by punctuation (Mahact)", () => {
    const mahactQuotes = [
      '"KNEEL." - Airo Shir Aur',
      "To most other races, the Mahact are a dark fairy tale turned to life. While some panic at their resurrection, others are misguided enough to believe they can use the Mahact to their own advantage.",
    ];
    expect(secondQuote("KNEEL", mahactQuotes)).toEqual({
      text: "To most other races, the Mahact are a dark fairy tale turned to life. While some panic at their resurrection, others are misguided enough to believe they can use the Mahact to their own advantage.",
      author: null,
    });
  });

  it("returns the first quote when the lore quote differs", () => {
    const lore =
      "Every house on the Promenade sends us its spies and its castoffs.";
    expect(secondQuote(lore, KELERES_QUOTES)).toEqual({
      text: "Our duty is to protect the billions of people in our galaxy, not the few hundred in these Council Chambers.",
      author: "Tribunii Harka Leeds",
    });
  });

  it("handles empty inputs", () => {
    expect(secondQuote(undefined, undefined)).toBeNull();
    expect(secondQuote("", [])).toBeNull();
    expect(secondQuote(CREUSS_QUOTES[0], [CREUSS_QUOTES[0]])).toBeNull();
  });

  it("never echoes the first asset quote when there is no lore quote", () => {
    expect(secondQuote("", CREUSS_QUOTES)).toBeNull();
  });
});

describe("introDossier loreQuote", () => {
  it("resolves official lore quotes and authors", () => {
    expect(loreQuote("ghost")).toEqual({
      text: "We do not mean to offend the honored ambassador. We mean only to imply that should his ship attempt to pass through the gate, it will not return.",
      author: "Emissary Taivra",
    });
  });

  it("resolves DS faction lore from DS_FACTION_LORE", () => {
    expect(loreQuote("augers")).toEqual({
      text: "Bring no questions to the Cradle. The Oracle has no ear for what you wish, only what will happen.",
      author: "The Weaver",
    });
  });

  it("returns null for an unknown faction", () => {
    expect(loreQuote("not-a-faction")).toBeNull();
  });
});

describe("introDossier parseDossier", () => {
  it("parses Creuss title plus five label/value rows", () => {
    expect(parseDossier(CREUSS_INFORMATION)).toEqual({
      title: "Shaleri Passage",
      rows: [
        { label: "Population", value: "Unknown" },
        { label: "Government", value: "Unknown" },
        { label: "Leadership", value: "Unknown" },
        { label: "Disposition", value: "Enigmatic" },
        { label: "Tendencies", value: "Expansionist" },
      ],
    });
  });

  it("parses the Keleres dossier with Location rows", () => {
    const dossier = parseDossier(KELERES_INFORMATION);
    expect(dossier?.title).toBe("Imperial Intelligence HQ");
    expect(dossier?.rows).toHaveLength(5);
    expect(dossier?.rows[0]).toEqual({
      label: "Location",
      value: "Mecatol City",
    });
  });

  it("turns a line without a colon into a row with an empty label", () => {
    expect(parseDossier("Title\nField: value\nBare line")).toEqual({
      title: "Title",
      rows: [
        { label: "Field", value: "value" },
        { label: "", value: "Bare line" },
      ],
    });
  });

  it("handles empty input", () => {
    expect(parseDossier(undefined)).toBeNull();
    expect(parseDossier("")).toBeNull();
    expect(parseDossier("   \n  ")).toBeNull();
  });
});

describe("introDossier spotlightSeconds", () => {
  it("clamps (105 - 3) / n to 13..19 seconds", () => {
    expect(spotlightSeconds(6)).toBe(17);
    expect(spotlightSeconds(1)).toBe(19);
    expect(spotlightSeconds(2)).toBe(19);
    expect(spotlightSeconds(8)).toBe(13);
    expect(spotlightSeconds(10)).toBe(13);
    expect(spotlightSeconds(0)).toBe(0);
  });

  it("ends the last slot of an 8-seat game before the 110 s music end", () => {
    expect(3 + 8 * spotlightSeconds(8)).toBeLessThan(110);
  });
});

describe("introDossier homePlanetArt", () => {
  const creussFaction = { home_system: "17", home_planets: ["creuss"] };
  const hacanFaction = {
    home_system: "16",
    home_planets: ["arretze", "hercant", "kamdorn"],
  };

  it("resolves Creuss to the planet Creuss cut from tile 51, not the gate", () => {
    const planets = homePlanetArt(creussFaction);
    expect(planets).toHaveLength(1);
    expect(planets[0].id).toBe("creuss");
    expect(planets[0].name).toBe("Creuss");
    expect(planets[0].art.src).toBe("/static/tiles_hd/planet/51_Creuss.webp");
    expect(planets[0].art.center).toEqual({ x: 206, y: 161 });
  });

  it("keeps Hacan's three home planets in data order", () => {
    const planets = homePlanetArt(hacanFaction);
    expect(planets.map((p) => p.id)).toEqual([
      "arretze",
      "hercant",
      "kamdorn",
    ]);
    expect(planets.map((p) => p.name)).toEqual([
      "Arretze",
      "Hercant",
      "Kamdorn",
    ]);
  });

  it("drops unknown planet ids and returns no art for empty input", () => {
    expect(homePlanetArt({ home_planets: ["nowhere", "creuss"] })).toHaveLength(
      1,
    );
    expect(homePlanetArt({ home_planets: ["nowhere"] })).toEqual([]);
    expect(homePlanetArt({ home_planets: [] })).toEqual([]);
  });
});
